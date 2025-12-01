from flask import Flask, request, jsonify, render_template
import time, json, hashlib
from typing import List, Dict, Any

app = Flask(__name__)

MINING_REWARD = 10 
DIFFICULTY = 4   


class Block:
    def __init__(self, index: int, transactions: List[Dict[str, Any]], timestamp: float, previous_hash: str, nonce: int = 0):
        self.index = index
        self.transactions = transactions
        self.timestamp = timestamp
        self.previous_hash = previous_hash
        self.nonce = nonce
        self.hash = self.compute_hash()

    def compute_hash(self) -> str:
        block_string = json.dumps({
            "index": self.index,
            "transactions": self.transactions,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce
        }, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

    def to_dict(self):
        return {
            "index": self.index,
            "transactions": self.transactions,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "hash": self.hash
        }


class Blockchain:
    def __init__(self):
        self.chain: List[Block] = []
        self.pending_transactions: List[Dict[str, Any]] = []
        self.balances: Dict[str, float] = {}
        self.create_genesis_block()

    def create_genesis_block(self):
        genesis = Block(0, [], time.time(), "0", 0)
        genesis.hash = genesis.compute_hash()
        self.chain.append(genesis)

    @property
    def last_block(self) -> Block:
        return self.chain[-1]

    def add_transaction(self, tx: Dict[str, Any]) -> int:
        required = ["from", "to", "waste_type", "weight_kg", "timestamp"]
        if not all(k in tx for k in required):
            raise ValueError("Transaction missing required fields.")

        reward = self.compute_reward(tx)
        tx["_reward"] = reward
        self.pending_transactions.append(tx)

        return self.last_block.index + 1

    def compute_reward(self, tx: Dict[str, Any]) -> float:
        base_per_kg = 0.5
        type_multiplier = {
            "plastic": 1.2,
            "metal": 1.5,
            "organic": 0.5,
            "paper": 1.0,
            "glass": 1.3
        }
        m = type_multiplier.get(tx.get("waste_type", "").lower(), 1.0)
        return round(base_per_kg * m * float(tx["weight_kg"]), 3)

    def proof_of_work(self, block: Block) -> str:
        block.nonce = 0
        computed_hash = block.compute_hash()
        prefix = "0" * DIFFICULTY

        while not computed_hash.startswith(prefix):
            block.nonce += 1
            computed_hash = block.compute_hash()

        return computed_hash

    def mine(self, miner_address: str) -> Block:
        if not self.pending_transactions:
            raise ValueError("No transactions to mine.")

        new_block = Block(
            index=self.last_block.index + 1,
            transactions=self.pending_transactions.copy(),
            timestamp=time.time(),
            previous_hash=self.last_block.hash
        )

        new_block.hash = self.proof_of_work(new_block)

        self.chain.append(new_block)

        self._increment_balance(miner_address, MINING_REWARD)

        for tx in self.pending_transactions:
            self._increment_balance(tx["to"], tx.get("_reward", 0))

        self.pending_transactions = []
        return new_block

    def _increment_balance(self, addr: str, amount: float):
        if addr not in self.balances:
            self.balances[addr] = 0.0
        self.balances[addr] += amount

    def is_chain_valid(self) -> bool:
        for i in range(1, len(self.chain)):
            prev = self.chain[i - 1]
            curr = self.chain[i]

            if curr.hash != curr.compute_hash():
                return False
            if curr.previous_hash != prev.hash:
                return False
            if not curr.hash.startswith("0" * DIFFICULTY):
                return False

        return True


wchain = Blockchain()


@app.route("/transaction", methods=["POST"])
def add_transaction():
    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400

    try:
        block_index = wchain.add_transaction(data)
        return jsonify({
            "message": f"Transaction will be added to Block {block_index}",
            "transaction": data
        }), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/mine", methods=["GET"])
def mine_block():
    miner = request.args.get("miner", "miner_1")
    try:
        block = wchain.mine(miner)
        return jsonify({
            "message": "New block mined",
            "block": block.to_dict(),
            "balances": wchain.balances
        })
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/chain", methods=["GET"])
def get_chain():
    return jsonify({
        "length": len(wchain.chain),
        "chain": [b.to_dict() for b in wchain.chain],
        "valid": wchain.is_chain_valid()
    })


@app.route("/balances", methods=["GET"])
def get_balances():
    return jsonify(wchain.balances)


@app.route("/pending", methods=["GET"])
def get_pending():
    return jsonify(wchain.pending_transactions)


@app.route("/validate", methods=["GET"])
def validate():
    return jsonify({"valid": wchain.is_chain_valid()})


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


if __name__ == "__main__":
    app.run(port=5000, debug=True)

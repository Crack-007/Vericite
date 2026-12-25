# Testnet Setup Guide — VeriCite (Bittensor SDK v11)

Track 1 requires a **live testnet subnet deployment and its NetUID**. Because creating a wallet and solving the faucet captcha must be done by you personally, follow these steps when you're ready:

## 1. Install Bittensor SDK v11
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
btcli --version   # should be 11.3.x
```

## 2. Create Testnet Wallets (owner, validator, miner)
```bash
btcli wallet create --wallet.name vc_owner --wallet.hotkey owner
btcli wallet create --wallet.name vc_validator --wallet.hotkey default
btcli wallet create --wallet.name vc_miner --wallet.hotkey default
```
Copy your `vc_owner` coldkey SS58 address (`btcli wallet list`). Never reuse mainnet passwords.

## 3. Claim Free Test TAO
Open **https://taoswap.org/testnet-faucet** in your browser, paste your `vc_owner` coldkey address, and complete the captcha.
- Each request sends **1 test TAO**.
- Subnet registration on testnet currently costs **1 test TAO**. Claim **~3 test TAO** total to cover subnet creation + miner/validator registration + small fees.

## 4. Check Subnet Slot & Register on Testnet
Testnet rate-limits subnet creation to **1 new subnet every 720 blocks (~2.4 hours)** network-wide.
```bash
btcli --network test query subnet-registration-cost --json
btcli --network test tx register-subnet -w vc_owner -H owner
```
Save the returned **NetUID**!

## 5. Start the Subnet & Register Your Neurons
```bash
btcli --network test tx start-call --netuid <NETUID> -w vc_owner -H owner
btcli --network test subnets register --netuid <NETUID> -w vc_validator -H default
btcli --network test subnets register --netuid <NETUID> -w vc_miner -H default
```

## 6. Run Live Validator Weights
Create `miners.json`:
```json
[
  {"id": "miner-honest", "uid": 1, "url": "http://127.0.0.1:8091"}
]
```
Then run:
```bash
PYTHONPATH=. python3 -m neurons.miner --port 8091 --miner-id miner-honest --policy honest
PYTHONPATH=. python3 -m neurons.validator \
  --miners miners.json \
  --network test \
  --netuid <NETUID> \
  --wallet vc_validator \
  --hotkey default \
  --live-weights \
  --rounds 5
```
Verify your subnet on chain:
```bash
btcli --network test query metagraph --netuid <NETUID> --json
```

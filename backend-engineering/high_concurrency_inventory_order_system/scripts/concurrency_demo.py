import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests


def main():
    parser = argparse.ArgumentParser(description="Concurrent inventory purchase demo")
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--product-id", type=int, required=True)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--quantity", type=int, default=1)
    args = parser.parse_args()

    def buy(index):
        response = requests.post(
            f"{args.url}/orders",
            headers={"Idempotency-Key": f"load-test-{index}"},
            json={"items": [{"product_id": args.product_id, "quantity": args.quantity}]},
            timeout=30,
        )
        return response.status_code

    results = []
    with ThreadPoolExecutor(max_workers=args.requests) as executor:
        futures = [executor.submit(buy, i) for i in range(args.requests)]
        for future in as_completed(futures):
            results.append(future.result())

    accepted = sum(code == 201 for code in results)
    rejected = sum(code == 409 for code in results)
    unexpected = len(results) - accepted - rejected

    print(f"Total requests: {len(results)}")
    print(f"Accepted:       {accepted}")
    print(f"Out of stock:   {rejected}")
    print(f"Unexpected:     {unexpected}")
    print("HTTP statuses:", {code: results.count(code) for code in sorted(set(results))})

    inventory = requests.get(f"{args.url}/products/{args.product_id}", timeout=10).json()
    print(f"Remaining stock: {inventory['available_quantity']}")


if __name__ == "__main__":
    main()

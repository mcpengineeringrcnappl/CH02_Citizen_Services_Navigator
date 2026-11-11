import argparse
import os

from .domain import AgencyDomain
from .permits_mcp import build_server as permits_server
from .store import Store
from .welfare_mcp import build_server as welfare_server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agency", choices=["permits", "welfare"], required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--trace", required=True)
    args = parser.parse_args()
    domain = AgencyDomain(Store(os.environ["DATABASE_URL"]), args.actor, args.workspace, args.agency, args.trace)
    {"permits": permits_server, "welfare": welfare_server}[args.agency](domain).run(transport="stdio")


if __name__ == "__main__":
    main()

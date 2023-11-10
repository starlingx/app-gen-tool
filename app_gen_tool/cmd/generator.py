"""Entry point for app generator CLI."""
import sys

from app_gen_tool.generator import main as gen_main


def main():
    """Main Method for CLI App Generator Tool."""
    gen_main(sys.argv[1:])


# Entry point here kept to allow for debug/testing.
if __name__ == "__main__":
    main()

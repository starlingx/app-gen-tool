"""Entry point for app generator CLI."""

from app_gen_tool.generator import main as gen_main


def main():
    """Main Method for CLI App Generator Tool."""
    gen_main()


# Entry point here kept to allow for debug/testing.
if __name__ == "__main__":
    main()

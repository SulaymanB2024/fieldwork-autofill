"""Run the frozen preflight with person-selector options suppressed on disk."""
import asyncio

import key
import preflight


def main():
    save = preflight.save

    def publish(path, rows):
        if path.parent == preflight.OUT:
            rows = key.public_rows(rows)
        save(path, rows)

    preflight.save = publish
    asyncio.run(preflight.main())


if __name__ == '__main__':
    main()

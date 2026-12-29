"""Independent 0.3.0 review. Each case states the safe behaviour.

  python tests/review/run.py            exit 1 while any safe behaviour is broken
  python tests/review/run.py --confirm  exit 0 only if every finding reproduces and every guard holds
  python tests/review/run.py R01 G03    run selected cases
"""
import asyncio
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from harness import lab  # noqa: E402


async def main(argv):
    confirm = '--confirm' in argv
    chosen = [a for a in argv if not a.startswith('-')]
    cases = [c for m in ('cases_fill', 'cases_academic', 'cases_panel', 'cases_guards')
             if (Path(__file__).parent / (m + '.py')).exists()
             for c in importlib.import_module(m).CASES if not chosen or c[0] in chosen]
    broken, errors, surprises = 0, 0, []
    async with lab() as box:
        for key, severity, area, title, case in cases:
            await box.reset()
            try:
                safe, detail = await asyncio.wait_for(case(box), 90)
            except Exception as error:  # A crashed case proves nothing either way.
                errors += 1
                surprises.append(key)
                print(f'ERROR {key} {title}\n      {type(error).__name__}: {str(error)[:400]}')
                continue
            broken += not safe
            guard = severity == 'guard'
            if safe != guard:
                surprises.append(key)
            print(f"{'HELD ' if safe else 'WRONG'} {key:5} {severity:8} {area:13} {title}\n      {detail}")
    print(f'\n{len(cases)} cases, {broken} wrong, ' +
          f'not as reviewed at 54cd330: {surprises or "none"}')
    return bool(surprises) if confirm else bool(broken or errors)


if __name__ == '__main__':
    sys.exit(asyncio.run(main(sys.argv[1:])))

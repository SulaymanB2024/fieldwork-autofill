"""Independent 0.3.0 review. Each case states the safe behaviour.

  python tests/review/run.py            exit 0 only when every case is safe
  python tests/review/run.py --confirm  exit 0 if the frozen 1eb634b build behaves as reported:
                                        OPEN cases still go wrong, fixed cases and guards hold
  ... --confirm-original                the same check for 54cd330, where no finding was fixed
  python tests/review/run.py R01 G03    run selected cases
"""
import asyncio
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from harness import lab  # noqa: E402


# Still wrong at 1eb634b. Every other case must hold; remove an id once it is fixed.
OPEN = set('R04b R05b R06b R07 R08 R09 R10 R11 R12 R13 R15 R17 R19 R20 R21'.split())


async def main(argv):
    original = '--confirm-original' in argv
    confirm = original or '--confirm' in argv
    chosen = [a for a in argv if not a.startswith('-')]
    cases = [c for m in ('cases_fill', 'cases_academic', 'cases_panel', 'cases_guards', 'cases_variations')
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
            expect_safe = severity == 'guard' if original else key not in OPEN
            if safe != expect_safe:
                surprises.append(key)
            print(f"{'HELD ' if safe else 'WRONG'} {key:5} {severity:8} {area:13} {title}\n      {detail}")
    print(f'\n{len(cases)} cases, {broken} wrong, ' +
          f'not as reported at {"54cd330" if original else "1eb634b"}: {surprises or "none"}')
    return bool(surprises) if confirm else bool(broken or errors)


if __name__ == '__main__':
    sys.exit(asyncio.run(main(sys.argv[1:])))

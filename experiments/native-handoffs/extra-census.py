# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Exercise the two production families absent from the real guests and broad witness suite."""
from pathlib import Path
import sys,json
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'tools'))
from native_checks import NativeChecks
from native_requirements import NATIVE_REQUIREMENTS
from native_tests import unit_source
from setup_nimony import installed
from pvm_native_ci import architecture
from pvm_ci_performance import execution_environment
# Reuse the exact reviewed instrumentation generator; fixture/application execution is not needed here.
source=Path(__file__).with_name('census.py').read_text()
prefix=source[:source.index('HERE=Path')]
namespace={'__name__':'handoff_extra','__file__':str(Path(__file__).with_name('census.py'))}
exec(compile(prefix,namespace['__file__'],'exec'),namespace)
OUT=namespace['OUT'];PATH=namespace['PATH'];OLD=namespace['OLD'];s=namespace['s']
# Name the two test-only mixed bridges separately; they do not represent production handoff opportunities.
s=s.replace('  if worker == flatNativePure: return 1','''  when defined(pvmPaidMixedLoopWitness):
    if worker == flatMixedPairEntry: return 0
  when defined(pvmMixedLoopEntryWitness):
    if worker == flatMixedLoopEntryWitness: return 0
  if worker == flatNativePure: return 1''')
checks=NativeChecks(OUT);compiler,_=installed();arch=architecture(__import__('platform').machine())
report={}
suites=['pvm_checked_read_arbitration','pvm_register_ring' if arch=='arm64' else 'pvm_register_ring_x86']
try:
 PATH.write_text(s)
 for suite in suites:
  profile=NATIVE_REQUIREMENTS[suite]
  defines=[('pvmX86Jit' if arch=='x86_64' else 'pvmArm64Jit') if d in ('pvmArm64Jit','pvmX86Jit') else d for d in profile['defines']]
  built,binary=checks.build(compiler,unit_source(suite),'census-'+suite,defines=defines,cflags=('-I'+str(ROOT/'native/pvm_jit'),),environment=execution_environment(),timeout=360)
  report[suite]={k:v for k,v in built.items() if k!='output'}
  (OUT/'extra-builds.json').write_text(json.dumps(report,indent=2))
  if built['exit_code']:raise RuntimeError(built['output'][-5000:])
  run=checks.command([binary],'census-'+suite+'-run',environment=execution_environment(),timeout=360)
  if run['exit_code']:raise RuntimeError(run['output'][-5000:])
  clean='\n'.join(l for l in run['output'].splitlines() if not l.startswith('HANDOFF-'))+'\n'
  assert clean.strip()==unit_source(suite).with_suffix('.output').read_text().strip(),clean[-3000:]
  print(suite,'PASS',flush=True)
finally:
 PATH.write_text(OLD)

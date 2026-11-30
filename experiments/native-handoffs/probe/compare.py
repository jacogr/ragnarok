# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Same checkout/cache/output build paths and checked full guests for the private continuation probe."""
from pathlib import Path
import sys,json,shutil,subprocess,hashlib,statistics
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'tools'))
from native_checks import NativeChecks
from setup_nimony import installed,cache_directory
from pvm_jit_platform import native_defines
from pvm_ci_performance import execution_environment,parse_application
OUT=ROOT/'build/handoffs';FIXTURES=OUT/'fixtures'
folder=OUT/'common';folder.mkdir(exist_ok=True)
checks=NativeChecks(folder);compiler,_=installed()
files=['src/pvm/internal/handler_fusion.nim']
# Apply only the separately retained prototype, then restore the target tree after all evidence.
import runpy
unchanged=(ROOT/files[0]).read_bytes()
runpy.run_path(str(Path(__file__).with_name('prototype.py')))
(OUT/'feature.patch').write_bytes(subprocess.check_output(['git','diff','--full-index','--',files[0]]))
original={n:(ROOT/n).read_bytes() for n in files};builds={}
if '--run-only' not in sys.argv:
 try:
  for role in ('master','candidate'):
   for n in files:(ROOT/n).write_bytes(subprocess.check_output(['git','show','HEAD:'+n]) if role=='master' else original[n])
   for driver in ('sieve','doom'):
    name='current-'+driver;cache=cache_directory(compiler,folder,name)
    if cache.exists():shutil.rmtree(cache)
    source=ROOT/'tests/performance'/('pvm_'+driver+'.nim')
    row,binary=checks.build(compiler,source,name,defines=(*native_defines(),'pvmArm64JitOwnerReceipt'),cflags=('-I'+str(source.parent),'-I'+str(ROOT/'native/pvm_jit')),environment=execution_environment(),timeout=360)
    builds[role+'-'+driver]={k:v for k,v in row.items() if k!='output'}
    (OUT/'normal-builds.json').write_text(json.dumps(builds,indent=2))
    if row['exit_code']:raise RuntimeError(row['output'][-5000:])
    shutil.copy2(binary,OUT/(role+'-'+driver))
    builds[role+'-'+driver]['sha256']=hashlib.sha256((OUT/(role+'-'+driver)).read_bytes()).hexdigest()
    (OUT/'normal-builds.json').write_text(json.dumps(builds,indent=2))
    print('BUILT',role,driver,flush=True)
 finally:
  for n,data in original.items():(ROOT/n).write_bytes(data)
for case in ('pinky','sieve','tick'):
 if case=='tick':
  folder=FIXTURES/'doom';size=1;extra=[(folder/'tick.events').stat().st_size];driver='doom'
  env=execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',RAGNAROK_PVM_DOOM_PHASE='tick',RAGNAROK_PVM_DOOM_PRICING='prepared',RAGNAROK_PVM_DOOM_PREPARATION='1',RAGNAROK_PVM_DOOM_TIMING='1',RAGNAROK_PVM_DOOM_ASSERT='0',RAGNAROK_PVM_LOCAL_ONECALL='0',RAGNAROK_PVM_DOOM_INPUT=folder,RAGNAROK_PVM_DOOM_LIFECYCLE='0',RAGNAROK_PVM_DOOM_ROM=folder/'doom1.wad')
 else:
  size=10000000 if case=='sieve' else 1;extra=[];driver='sieve';folder=FIXTURES/case
  env=execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',RAGNAROK_PVM_GUEST=case,RAGNAROK_PVM_PRICING='prepared',RAGNAROK_PVM_SIEVE_SAMPLES='13',RAGNAROK_PVM_SIEVE_CLOCK='1',RAGNAROK_PVM_SIEVE_INPUT=folder/f'input-{size}.bin',RAGNAROK_PVM_SIEVE_EXPECTED=folder/f'expected-{size}.bin')
  if case=='sieve':env['RAGNAROK_PVM_SIEVE_ARTIFACT']=str(ROOT/'tests/fixtures/pvm-sieve/sieve.polkavm')
 pairs=[]
 for pair in range(11):
  rows={}
  for role in ('candidate','master') if pair%2 else ('master','candidate'):
   r=NativeChecks(OUT).command([OUT/(role+'-'+driver)],f'local-{case}-{pair}-{role}',environment=env,timeout=360)
   if r['exit_code']:raise RuntimeError(r['output'][-5000:])
   parsed=parse_application(r['output'],'jit',case,size,*extra,require_full=True)
   assert parsed['policy']['actual']=='jit'
   rows[role]=parsed
  pairs.append(rows)
 (OUT/(case+'-paired.json')).write_text(json.dumps(pairs,indent=2))
 for phase in ('cold','warm'):
  def value(row):
   a=row['invocation']['samples'];return a[0]['cpu_ns'] if phase=='cold' else statistics.median(x['cpu_ns'] for x in a[5:])
  ratios=[value(p['candidate'])/value(p['master'])-1 for p in pairs]
  print(case,phase,statistics.median(ratios)*100,ratios,flush=True)

# Profile the exact uninstrumented clock images; the worker stays schedulable.
from pvm_instruction_profile import calibrate_scope,collect,profile_counts
from pvm_x86_jit_profile import selected_symbol
from pvm_native_samples import validate_native_sample_totals
checks=NativeChecks(OUT);calibration={'builds':[],'controls':[]};calibrate_scope(checks,calibration)
ordinary=checks.command
def command(args,name,**kwargs):
 if args[:2]==['valgrind','--tool=callgrind']:
  args=[args[0],'--fair-sched=yes','--scheduling-quantum=1000',*args[1:]]
 return ordinary(args,name,**kwargs)
checks.command=command
folder=FIXTURES/'pinky'
env=execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',RAGNAROK_PVM_GUEST='pinky',RAGNAROK_PVM_PRICING='prepared',RAGNAROK_PVM_SIEVE_SAMPLES='13',RAGNAROK_PVM_SIEVE_CLOCK='1',RAGNAROK_PVM_SIEVE_INPUT=folder/'input-1.bin',RAGNAROK_PVM_SIEVE_EXPECTED=folder/'expected-1.bin')
profiles={'calibration':calibration}
for role in ('master','candidate'):
 binary=OUT/(role+'-sieve')
 row=ordinary(['nm','--defined-only',binary],role+'-symbols')
 scope=selected_symbol(row['output'],'runPreparedKernel')
 raw,last=collect(checks,binary,'profile-'+role,scope,env,720,dump_symbols=(scope,),executions=13)
 if raw['exit_code']:raise RuntimeError(raw['output'][-5000:])
 parsed=parse_application(raw['output'],'jit','pinky',1,require_full=True)
 samples=validate_native_sample_totals(parsed['diagnostics']['scope_observations'],parsed['native'],'jit','guest-process')['samples']
 work=[{k:samples[i][k]-samples[i-1][k] for k in ('calls','operations','branches','headers')} for i in range(5,13)]
 assert all(r==dict(calls=207604,operations=29085521,branches=188683,headers=0) for r in work),work
 profiles[role]={'events':profile_counts(last.read_text()),'work':work,'sha256':hashlib.sha256(binary.read_bytes()).hexdigest()}
(OUT/'instructions.json').write_text(json.dumps(profiles,indent=2))
print('INSTRUCTIONS',100*(profiles['candidate']['events']['Ir']/profiles['master']['events']['Ir']-1),flush=True)
(ROOT/files[0]).write_bytes(unchanged)

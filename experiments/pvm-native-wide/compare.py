# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Same-runner complete guest comparison and exact normal-image final-call instruction profiles."""
from pathlib import Path
from hashlib import sha256
from statistics import median
import gzip,json,os,shutil,subprocess,sys
from native_checks import NativeChecks
from setup_nimony import installed,cache_directory
from pvm_ci_performance import execution_environment,parse_application
from pvm_jit_platform import native_defines
from pvm_native_samples import validate_native_sample_totals
from pvm_instruction_profile import calibrate_scope,collect,profile_counts
from pvm_x86_jit_profile import selected_symbol
from pvm_native_ci import host_identity
ROOT=Path.cwd();HERE=Path(__file__).resolve().parent
OUT=ROOT/'build/pvm-native-wide';OUT.mkdir(parents=True,exist_ok=True)
FIXTURES=OUT/'fixtures'
MASTER=os.environ['PVM_BASE_REVISION'];FEATURE=os.environ['PVM_TARGET_REVISION']
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==FEATURE
changed=subprocess.check_output(['git','diff','--name-only',MASTER,FEATURE,'--','src/pvm'],text=True).splitlines()
assert changed and all(name.startswith('src/pvm/') and name.endswith('.nim') for name in changed)
original={n:(ROOT/n).read_bytes() for n in changed}
patch=subprocess.check_output(['git','diff','--full-index',MASTER,FEATURE])
(OUT/'feature.patch').write_bytes(patch)
for name,digest in json.loads((HERE/'fixture-hashes.json').read_text()).items():
 p=FIXTURES/name;p.parent.mkdir(parents=True,exist_ok=True)
 data=(ROOT/'vendor/polkavm/examples/doom/roms/doom1.wad').read_bytes() if name.endswith('.wad') else gzip.decompress((HERE/'fixtures'/(name+'.gz')).read_bytes())
 assert sha256(data).hexdigest()==digest;p.write_bytes(data)
compiler,_=installed();folder=ROOT/'build/tests/pvm-performance';folder.mkdir(parents=True,exist_ok=True)
checks=NativeChecks(OUT);native=NativeChecks(folder)
report={'master':MASTER,'feature':FEATURE,'host':host_identity(),'patch_sha256':sha256(patch).hexdigest(),'builds':{},'cases':{},'profiles':{},'fixtures':json.loads((HERE/'fixture-hashes.json').read_text()),'compiler_sha256':sha256(compiler.read_bytes()).hexdigest(),'clang':subprocess.check_output(['clang','--version'],text=True),'controller_sha256':sha256(Path(__file__).read_bytes()).hexdigest()}
try:
 for role in ('master','candidate'):
  for n,data in original.items():(ROOT/n).write_bytes(subprocess.check_output(['git','show',MASTER+':'+n]) if role=='master' else data)
  for driver,label in [('sieve','current-guest'),('doom','current-doom')]:
   source=ROOT/'tests/performance'/('pvm_'+driver+'.nim');cache=cache_directory(compiler,folder,label)
   assert cache.resolve().is_relative_to(folder.resolve())
   if cache.exists():shutil.rmtree(cache)
   row,binary=native.build(compiler,source,label,defines=(*native_defines(),'pvmArm64JitOwnerReceipt'),cflags=('-I'+str(source.parent),'-I'+str(ROOT/'native/pvm_jit')),environment=execution_environment(),timeout=360)
   if row['exit_code']:raise RuntimeError(row['output'][-5000:])
   archive=OUT/(role+'-'+driver);shutil.copy2(binary,archive)
   shutil.copyfile(ROOT/row['log'],OUT/(role+'-'+driver+'-build.log'))
   report['builds'][role+'-'+driver]={'command':row['command'],'sha256':sha256(archive.read_bytes()).hexdigest()}
   print('BUILT',role,driver,flush=True)
finally:
 for n,data in original.items():(ROOT/n).write_bytes(data)
# Seal the entire production/driver/profile input closure after restoring the measured feature.
report['source_seals']={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for base in ('src','native/pvm_jit','tests/performance','tests/support','spec') for p in (ROOT/base).rglob('*') if p.is_file()}
report['changed_source_seals']={n:sha256(data).hexdigest() for n,data in original.items()}
def invocation(case):
 """Use the canonical thirteen complete calls and original checked-output validation."""
 if case=='tick':
  p=FIXTURES/'doom'
  return 'doom',1,[(p/'tick.events').stat().st_size],execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',RAGNAROK_PVM_DOOM_PHASE='tick',RAGNAROK_PVM_DOOM_PRICING='prepared',RAGNAROK_PVM_DOOM_PREPARATION='1',RAGNAROK_PVM_DOOM_TIMING='1',RAGNAROK_PVM_DOOM_ASSERT='0',RAGNAROK_PVM_LOCAL_ONECALL='0',RAGNAROK_PVM_DOOM_INPUT=p,RAGNAROK_PVM_DOOM_LIFECYCLE='0',RAGNAROK_PVM_DOOM_ROM=p/'doom1.wad')
 size=10000000 if case=='sieve' else 1;p=FIXTURES/case
 env=execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',RAGNAROK_PVM_GUEST=case,RAGNAROK_PVM_PRICING='prepared',RAGNAROK_PVM_SIEVE_SAMPLES='13',RAGNAROK_PVM_SIEVE_CLOCK='1',RAGNAROK_PVM_SIEVE_INPUT=p/f'input-{size}.bin',RAGNAROK_PVM_SIEVE_EXPECTED=p/f'expected-{size}.bin')
 if case=='sieve':env['RAGNAROK_PVM_SIEVE_ARTIFACT']=str(ROOT/'tests/fixtures/pvm-sieve/sieve.polkavm')
 return 'sieve',size,[],env
def work(parsed):
 """Extract complete per-invocation credited work, never infer missing/zero activity as native success."""
 rows=validate_native_sample_totals(parsed['diagnostics']['scope_observations'],parsed['native'],'jit','guest-process')['samples']
 return [{k:rows[i][k]-rows[i-1][k] for k in ('calls','operations','branches','headers')} for i in range(5,13)]
settled={}
for case in ('pinky','sieve','tick'):
 driver,size,extra,env=invocation(case);pairs=[]
 for pair in range(11):
  rows={}
  for role in ('candidate','master') if pair%2 else ('master','candidate'):
   run=checks.command([OUT/(role+'-'+driver)],f'{case}-{pair}-{role}',environment=env,timeout=360)
   if run['exit_code']:raise RuntimeError(run['output'][-5000:])
   parsed=parse_application(run['output'],'jit',case,size,*extra,require_full=True)
   assert parsed['policy']['actual']=='jit' and len(parsed['invocation']['samples'])==13
   if case!='tick':
    native_work=work(parsed)
    assert len(native_work)==8 and all(x==native_work[0] and x['operations']>0 for x in native_work)
    if case=='pinky':
     assert native_work[0]['operations']>1000000
     if role=='master':assert native_work[0]==dict(calls=207604,operations=29085521,branches=188683,headers=0)
    else:assert native_work[0]==dict(calls=1,operations=104999982,branches=1,headers=1)
    if (case,role) in settled:assert native_work[0]==settled[case,role]
    settled[case,role]=native_work[0]
   rows[role]=parsed
  pairs.append(rows)
 metrics={}
 for phase in ('cold','warm'):
  for clock in ('cpu_ns','wall_ns'):
   def value(row):
    s=row['invocation']['samples'];return s[0][clock] if phase=='cold' else median(x[clock] for x in s[5:])
   changes=[value(r['candidate'])/value(r['master'])-1 for r in pairs]
   metrics[phase+'_'+clock]={'percent':100*median(changes),'faster':sum(x<0 for x in changes),'pairs':changes}
 report['cases'][case]={'pairs':pairs,'summary':metrics}
 print('TIMING',case,json.dumps(metrics),flush=True)
 (OUT/'paired.json').write_text(json.dumps(report,indent=2))
calibration={'builds':[],'controls':[]};calibrate_scope(checks,calibration);report['calibration']=calibration
ordinary=checks.command
def command(args,name,**kwargs):
 """Let the owner/compiler thread run under Callgrind; discard every instrumented clock."""
 if args[:2]==['valgrind','--tool=callgrind']:args=[args[0],'--fair-sched=yes','--scheduling-quantum=1000',*args[1:]]
 return ordinary(args,name,**kwargs)
checks.command=command
_,_,_,env=invocation('pinky')
for role in ('master','candidate'):
 binary=OUT/(role+'-sieve');symbols=ordinary(['nm','--defined-only',binary],role+'-symbols')
 scope=selected_symbol(symbols['output'],'runPreparedKernel')
 raw,last=collect(checks,binary,'profile-'+role,scope,env,900,dump_symbols=(scope,),executions=13)
 if raw['exit_code']:raise RuntimeError(raw['output'][-5000:])
 parsed=parse_application(raw['output'],'jit','pinky',1,require_full=True)
 observed=work(parsed);assert all(x==settled['pinky',role] for x in observed)
 report['profiles'][role]={'events':profile_counts(last.read_text()),'work':observed,'sha256':sha256(binary.read_bytes()).hexdigest()}
report['instruction_change_pct']=100*(report['profiles']['candidate']['events']['Ir']/report['profiles']['master']['events']['Ir']-1)
report['tool_seals']={str(Path(m.__file__).resolve().relative_to(ROOT)):sha256(Path(m.__file__).read_bytes()).hexdigest() for m in tuple(sys.modules.values()) if getattr(m,'__file__',None) and Path(m.__file__).suffix=='.py' and Path(m.__file__).resolve().is_relative_to(ROOT/'tools')}
report['source_seals']['tests/support/pvm_profile_control.c']=sha256((ROOT/'tests/support/pvm_profile_control.c').read_bytes()).hexdigest()
(OUT/'paired.json').write_text(json.dumps(report,indent=2))
print('INSTRUCTIONS',report['instruction_change_pct'],flush=True)

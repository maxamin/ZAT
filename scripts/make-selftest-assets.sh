#!/bin/sh
# Copies host-generated fixtures (independent oracles) into the APK self-test asset dir.
set -eu
cd "$(dirname "$0")/../fixtures/evm"
mkdir -p selftest
cp keccak.jsonl selftest/keccak.jsonl
cp abi/valid.jsonl selftest/abi-valid.jsonl
cp abi/malformed.jsonl selftest/abi-malformed.jsonl
python3 -I -c "
import json
import glob
rows=[json.loads(l) for l in open('bytecode/corpus.jsonl')]
sigs={}
for a in glob.glob('contracts/out-*/*.sol/*.json'):
    for s,sel in json.load(open(a)).get('methodIdentifiers',{}).items(): sigs['0x'+sel]=s[s.index('('):]
open('selftest/selectors.jsonl','w').write(''.join(json.dumps({'id':r['id'],'hex':r['hex'],'selectors':r['selectors'],'signatures':{x:sigs[x] for x in r['selectors']}})+'\n' for r in rows if r['kind']=='runtime'))
"
sha256sum selftest/*.jsonl > selftest/SHA256SUMS
echo "selftest assets: $(ls selftest | wc -l) files"

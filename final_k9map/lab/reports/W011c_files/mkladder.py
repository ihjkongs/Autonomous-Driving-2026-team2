import json, sys
lad = json.load(open(sys.argv[1])); out = sys.argv[2]
L = [dict(vmax=l['vmax'], teachers=[v for v in l['teachers'] if v.startswith('Ku12')]) for l in lad['levels']]
L = [l for l in L if l['teachers']]
json.dump(dict(lad, rule=lad['rule'] + '; W011c: Ku 0.12 teachers only (W011 6.5 student hit the TM wall at s 25.7 with 4-15 cm teachers)', levels=L), open(out, 'w'), indent=1, ensure_ascii=False)
print('W011C_LADDER', ' '.join('%s:%s' % (l['vmax'], ','.join(l['teachers'])) for l in L))

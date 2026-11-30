import json, math, sys
D = json.load(open('shorts/library/story_data.json')); n = int(round(D['shots'][-1]['t1']*60)); k = int(sys.argv[1]) if len(sys.argv) > 1 else 20; per = math.ceil(n/k)
print('shards=' + json.dumps(list(range(math.ceil(n/per))))); print('per=%d' % per); print('total=%d' % n)

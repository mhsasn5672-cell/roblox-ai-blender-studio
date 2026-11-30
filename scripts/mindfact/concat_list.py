import os, sys
fs = sorted(os.listdir(sys.argv[1])); open(sys.argv[2], 'w').write(''.join("file '%s'\n" % os.path.abspath(os.path.join(sys.argv[1], f)) for f in fs)); print(len(fs), 'chunks')

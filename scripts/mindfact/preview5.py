"""Runs story.py with the reference style pass (style_ref2.py) injected before rendering starts."""
import os
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, 'story.py'); src = open(P).read()
mark = "frames = E('FRAMES')"; assert mark in src
src = src.replace(mark, "exec(open(os.path.join(HERE_STYLE, 'style_ref2.py')).read(), globals())\n" + mark, 1)
exec(compile(src, P, 'exec'), {'__name__': '__main__', '__file__': P, 'HERE_STYLE': HERE})

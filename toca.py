"""Só para testes: solta um PCM no ritmo de um microfone, com silêncio no fim."""
import sys, time
d = open(sys.argv[1], "rb").read()
while True:
    q, d = d[:3200] or bytes(3200), d[3200:]
    sys.stdout.buffer.write(q); sys.stdout.buffer.flush(); time.sleep(0.1)

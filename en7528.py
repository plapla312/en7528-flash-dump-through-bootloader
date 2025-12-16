#!/usr/bin/env python
# -*- coding: utf-8 -*-

#sudo python3 /home/plapla/Desktop/en7528.py --serial /dev/ttyUSB0 --addr 0xbc000000 --size 0x1000000 --block 0x512 --read dump.bin

"""
Leer memoria vía CLI serie tipo:
    bldr> dump <addr> <len>
y guardarla a fichero.
"""

from __future__ import division, print_function
import sys, re, time, serial
from optparse import OptionParser

# ---------- configuración ----------
PROMPT      = b'bldr>'       # <--- bytes
BAUD        = 115200
TIMEOUT     = 5              # segundos
BLOCK       = 10240
# -----------------------------------

# regex sobre bytes: acepta dirección y captura los bytes
#LINE_RE = re.compile(rb'^[0-9a-f]{8}\s+((?:[0-9a-f]{2}[\s\.]?){1,16})')
LINE_RE = re.compile(rb'^[0-9a-f]{8}\s+((?:[0-9a-f]{2}[\s\.]){1,16}[0-9a-f]{2})')

#def wait_prompt(ser):
#    """Lee hasta encontrar PROMPT; devuelve True si ok."""
#    ser.flushInput()
#    while True:
#        ser.write(b'1\r')                # entrar en boot mode
#        line = ser.readline()            # bytes

#        if PROMPT in line:
#            ser.write(b'\r')             # CLI limpio
#            time.sleep(0.2)
#            ser.flushInput()
#            return True

def wait_prompt(ser):
    """Detecta si ya estamos en el CLI o fuerza entrada en boot mode."""
    ser.timeout = 1
    echo = ser.read(100)          # leemos lo que haya
    if b'bldr>' in echo:          # ya estamos dentro
        ser.reset_input_buffer()
        print('Prompt ya presente')
        return True

    # no lo vemos → procedimiento clásico
    ser.timeout = TIMEOUT
    ser.reset_input_buffer()
    for i in range(10):
        ser.write(b'1\r')         # entrar en boot mode
        time.sleep(0.2)
        line = ser.readline()
        if b'bldr>' in line:
            ser.write(b'\r')      # limpiar línea
            time.sleep(0.1)
            ser.reset_input_buffer()
            print('Prompt detectado')
            return True
    print('Prompt NO detectado')
    return False

def memreadblock(ser, addr, size):
    cmd = 'dump {addr:x} {size:x}\r'.format(addr=addr, size=size).encode()
    print('>>> ENVÍO:', repr(cmd))
    ser.write(cmd)

    data = bytearray()
    while True:
        line = ser.readline()
        if not line:
            continue
        print('  raw:', repr(line))

        # >>> 1. saltamos el eco del comando
        if line.strip() == cmd.strip():
            continue

        # >>> 2. match con la línea de datos
        m = LINE_RE.match(line)
        if not m:            # fin del volcado (línea vacía o prompt)
            break

        hex_field = m.group(1).replace(b'.', b' ')
        for b in hex_field.split():
            data.append(int(b, 16))
    return data

def memread(ser, path, addr, size, block):
    """Descarga 'size' bytes desde 'addr' y los guarda en 'path'."""
    with open(path, 'wb') as f:
        done = 0
        while size:
            chunk = min(size, block)
            print('\r{:.1f}%  ({}/{} bytes)'.format(
                  100 * done / (done + size), done, done + size), end='')
            data = memreadblock(ser, addr, chunk)
            if len(data) != chunk:
                print('\n[!] short read: expected {}, got {}'.format(chunk, len(data)))
                return
            f.write(data)
            addr += chunk
            size -= chunk
            done += chunk
        print('\r100%  ({}/{} bytes)  '.format(done, done))

def main():
    parser = OptionParser(usage='%prog [options]', version='%prog 0.2')
    parser.add_option('--serial', dest='serial', default='/dev/ttyUSB0',
                      help='serial port (default %default)')
    parser.add_option('--read', dest='read', metavar='FILE',
                      help='save memory dump to FILE')
    parser.add_option('--addr', dest='addr', metavar='ADDR',
                      help='start address (hex or dec)')
    parser.add_option('--size', dest='size', metavar='BYTES',
                      help='number of bytes to read')
    parser.add_option('--block', dest='block', type='int', default=BLOCK,
                      metavar='SIZE', help='block size (default %default)')
    opts, args = parser.parse_args()
    if args or not opts.read or not opts.addr or not opts.size:
        parser.error('missing required arguments')

    ser = serial.Serial(opts.serial, BAUD, timeout=TIMEOUT)
    try:
        if not wait_prompt(ser):
            print('No prompt detected – abort.')
            return
        memread(ser, opts.read, int(opts.addr, 0), int(opts.size, 0), opts.block)
    finally:
        ser.close()

if __name__ == '__main__':
    main()
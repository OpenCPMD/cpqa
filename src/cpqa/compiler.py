# CPQA is a Quality Assurance framework for CP2K.
# (license header unchanged)

import os, subprocess

__all__ = ['update_source', 'compile_program']

def update_source(config):
    if config.cvs_update is None:
        print('... Skipping source code update.')
    else:
        print('... Updating to latest version of the source.')
        cvs_outfn = os.path.join(os.path.abspath(config.tstdir), 'cvs.log')
        f = open(cvs_outfn, 'w')
        p = subprocess.Popen(
            config.cvs_update,
            cwd=os.path.join(config.root),
            stdout=f,
            stderr=subprocess.STDOUT,
            shell=True,
        )
        p.wait()
        f.close()

def compile_program(config):
    print('... Compiling.')
    make_outfn = os.path.join(os.path.abspath(config.tstdir), 'compile.log')
    f = open(make_outfn, 'w')
    p = subprocess.Popen(
        config.make,
        cwd=config.makedir,
        stdout=f,
        stderr=subprocess.STDOUT,
        shell=True,
    )
    retcode = p.wait()
    f.close()
    if retcode != 0:
        raise RuntimeError('Compilation failed.')
    if not os.path.isfile(config.bin):
        raise IOError('Could not locate binary: %s' % config.bin)
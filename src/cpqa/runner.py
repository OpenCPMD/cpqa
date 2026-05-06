# CPQA is a Quality Assurance framework for CP2K.
# (license header unchanged)

import os, subprocess, shutil, pickle, copy
from functools import cmp_to_key

from cpqa.shell import du

__all__ = ['Runner']


class Runner(object):
    def __init__(self, work):
        self.work = work
        self.config = work.config
        test_inputs = self.config.filter_inputs_name(self.work.test_inputs)
        self.load_references(test_inputs)
        self.test_inputs = self.config.filter_inputs_timing(test_inputs)
        self.select_dependencies()
        self.sort_test_inputs()
        self.copy_inputs()
        # self.create_makefile()
        # self.run_makefile()
        self.run_tests()
        self.collect_test_results()
        self.get_disk_usage()

    def load_references(self, test_inputs):
        for test_input in test_inputs:
            fn = os.path.join(self.config.refdir, test_input.path_pp)
            if os.path.isfile(fn):
                f = open(fn, 'rb')
                test_input.ref_result = pickle.load(f)
                f.close()
            else:
                test_input.ref_result = None

    def _with_dependencies(self, original):
        with_deps = set([])
        unchecked = set(original)
        while len(unchecked) > 0:
            tocheck = unchecked.pop()
            for depend in tocheck.depends:
                if depend not in with_deps:
                    unchecked.add(depend)
            with_deps.add(tocheck)
        return with_deps

    def select_dependencies(self):
        print('... Adding dependency tests.')
        original = set(self.test_inputs)
        extra = self._with_dependencies(original) - original
        self.load_references(extra)
        self.test_inputs.extend(extra)
        print('... Total number of jobs: %i' % len(self.test_inputs))

    def sort_test_inputs(self):
        for test_input in self.test_inputs:
            with_deps = self._with_dependencies([test_input])
            sort_key = 0.0
            for tmp in with_deps:
                if tmp.ref_result is None:
                    sort_key = None
                    break
                else:
                    sort_key += tmp.ref_result.seconds
            test_input.sort_key = sort_key

        def compare(ti1, ti2):
            if ti1.sort_key is None and ti2.sort_key is None:
                return 0
            elif ti1.sort_key is None:
                return +1
            elif ti2.sort_key is None:
                return -1
            else:
                return -1 if ti1.sort_key < ti2.sort_key else (1 if ti1.sort_key > ti2.sort_key else 0)
        self.test_inputs.sort(key=cmp_to_key(compare), reverse=True)

    def copy_inputs(self):
        print('... Copying inputs and related files.')
        all_paths = set([])
        for test_input in self.test_inputs:
            all_paths.add(test_input.path_inp)
            for path_extra in test_input.paths_extra:
                all_paths.add(path_extra)
        for path in all_paths:
            src_path = os.path.join(self.config.indir, path)
            dirname = os.path.dirname(path)
            dst_dir = os.path.join(self.config.tstdir, dirname)
            if not os.path.isdir(dst_dir):
                os.makedirs(dst_dir)
            shutil.copy(src_path, dst_dir)

    def run_tests(self):
        if self.config.mpi_prefix is None:
            max_task = self.config.nproc
        else:
            max_task = self.config.nproc // self.config.nproc_mpi
        todo = copy.copy(self.test_inputs)
        running = {}
        done = set([])
        print('~~~~ ~~~~~~~~~~ ~~~~~~ ~~~~~~ ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~')
        print('Prog   Flags    Binary Script Test')
        print('~~~~ ~~~~~~~~~~ ~~~~~~ ~~~~~~ ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~')
        counter = 0.0
        total = len(todo)
        waiting = False
        while len(todo) > 0 or len(running) > 0:
            if len(running) >= max_task or len(todo) == 0 or waiting:
                pid, retcode = os.wait()
                p, test_input = running.pop(pid)
                lines = p.stdout.readlines()
                if retcode != 0:
                    print('Test driver script returned a non-zero exit code')
                    for line in lines:
                        print(line[:-1])
                else:
                    for line in lines:
                        if line.startswith('CPQA-PREFIX'):
                            counter += 1
                            percent = float(counter)/total*100
                            print('%3.0f%%' % percent, line[12:-1])
                            break
                done.add(test_input)
            waiting = False
            if len(todo) == 0:
                continue
            test_input = None
            for i in range(len(todo)):
                accepted = True
                for depend in todo[i].depends:
                    if depend not in done:
                        accepted = False
                        break
                if accepted:
                    test_input = todo.pop(i)
                    break
            if test_input is None:
                waiting = True
                continue
            if self.config.mpi_prefix is None:
                args = [
                    'cpqa-driver.py',
                    os.path.abspath(self.config.bin),
                    test_input.path_inp, self.config.refdir, self.config.ppdir
                ]
            else:
                if self.config.mpi_suffix is None:
                    args = [
                        'cpqa-driver.py',
                        os.path.abspath(self.config.bin),
                        test_input.path_inp, self.config.refdir, self.config.ppdir,
                        self.config.mpi_prefix
                    ]
                else:
                    args = [
                        'cpqa-driver.py',
                        os.path.abspath(self.config.bin),
                        test_input.path_inp, self.config.refdir, self.config.ppdir,
                        self.config.mpi_prefix, self.config.mpi_suffix
                    ]
            p = subprocess.Popen(args, cwd=self.config.tstdir, stdout=subprocess.PIPE,
                                 universal_newlines=True)
            running[p.pid] = (p, test_input)
        print('~~~~ ~~~~~~~~~~ ~~~~~~ ~~~~~~ ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~')

    def collect_test_results(self):
        print('... Collecting test results.')
        for test_input in self.test_inputs:
            fn = os.path.join(self.config.tstdir, test_input.path_pp)
            if os.path.isfile(fn):
                f = open(os.path.join(self.config.tstdir, test_input.path_pp), 'rb')
                test_input.tst_result = pickle.load(f)
                f.close()
            else:
                print('Could not find', fn)
                test_input.tst_result = None

    def get_disk_usage(self):
        self.refsize = du(self.config.refdir)
        self.tstsize = du(self.config.tstdir)
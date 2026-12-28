/* Benchmark only. Decode one pinned standalone Zstd frame to a contiguous
   buffer, even for the 1 GB TAR. This extension is separate from ACA. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "_vendor/zstd/zstd.h"

#define TARBALL_LIMIT 1000007680

static PyObject *decode(PyObject *self, PyObject *args) {
    PyObject *input;
    Py_ssize_t size;
    if (!PyArg_ParseTuple(args, "Sn:decode", &input, &size)) return NULL;
    Py_ssize_t n = PyBytes_Size(input);
    const char *src = PyBytes_AsString(input);
    if (!src) return NULL;
    if (n < 1 || n > TARBALL_LIMIT || size < 1 || size > TARBALL_LIMIT ||
        ZSTD_getFrameContentSize(src, (size_t)n) != (unsigned long long)size ||
        ZSTD_findFrameCompressedSize(src, (size_t)n) != (size_t)n) {
        PyErr_SetString(PyExc_ValueError, "Expected one known-size benchmark frame");
        return NULL;
    }
    PyObject *out = PyBytes_FromStringAndSize(NULL, size);
    if (!out) return NULL;
    char *dst = PyBytes_AsString(out);
    if (!dst) {
        Py_DECREF(out);
        return NULL;
    }
    size_t wrote;
    Py_BEGIN_ALLOW_THREADS
    wrote = ZSTD_decompress(dst, (size_t)size, src, (size_t)n);
    Py_END_ALLOW_THREADS
    if (ZSTD_isError(wrote) || wrote != (size_t)size) {
        Py_DECREF(out);
        PyErr_SetString(PyExc_ValueError, "Corrupt Zstd control");
        return NULL;
    }
    return out;
}

static PyMethodDef methods[] = {
    {"decode", decode, METH_VARARGS, "Decode one standalone Zstd control."},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef control = {
    PyModuleDef_HEAD_INIT, "aca_bench_zstd", NULL, -1, methods
};

PyMODINIT_FUNC PyInit_aca_bench_zstd(void) {
    return PyModule_Create(&control);
}

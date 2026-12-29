import ctypes as C
import json


class Engine:
    def __init__(self):
        lib = self.lib = C.CDLL("./libtinyasr.so")
        ptr, string, size, uint = C.c_void_p, C.c_char_p, C.c_size_t, C.c_uint32

        def bind(name, result, *args):
            fn = getattr(lib, "tinyasr_" + name)
            fn.argtypes, fn.restype = args, result
            setattr(self, name, fn)

        bind("load_file", ptr, string, string, ptr, size)
        bind("set_threads", None, ptr, uint)
        bind("file_new", ptr, ptr, string, uint, ptr, size)
        bind("file_push", None, ptr, ptr, size)
        bind("file_next", string, ptr)
        bind("file_finish", None, ptr)
        bind("file_free", None, ptr)
        bind("free", None, ptr)
        err = C.create_string_buffer(512)
        self.model = self.load_file(b"fa.tzf", b"silero_vad.onnx", err, len(err))
        if not self.model:
            raise RuntimeError(err.value.decode())
        self.set_threads(self.model, 4)

    def decode(self, pcm):
        return self.decode_chunks(pcm[i:i+64000] for i in range(0, len(pcm), 64000))

    def decode_chunks(self, chunks):
        err = C.create_string_buffer(512)
        handle = self.file_new(self.model, b"fa", 4, err, len(err))
        if not handle:
            raise RuntimeError(err.value.decode())
        words = []

        def drain():
            while batch := self.file_next(handle):
                words.extend(w["text"] for w in json.loads(batch))

        try:
            for data in chunks:
                buf = (C.c_float * (len(data)//4)).from_buffer_copy(data)
                self.file_push(handle, buf, len(buf))
                drain()
            self.file_finish(handle)
            drain()
            return " ".join(words).strip()
        finally:
            self.file_free(handle)

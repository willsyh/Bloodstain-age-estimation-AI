"""List a remote zip's contents using HTTP range requests, without downloading it."""
import io
import sys
import urllib.request
import zipfile


class RangeFile(io.RawIOBase):
    def __init__(self, url):
        self.url, self.pos = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
            self.size = int(r.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size or not len(buf):
            return 0
        end = min(self.pos + len(buf), self.size) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            if r.status != 206:
                raise OSError("server ignored the range request")
            data = r.read()
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


if __name__ == "__main__":
    with zipfile.ZipFile(io.BufferedReader(RangeFile(sys.argv[1]), 65536)) as z:
        for i in z.infolist():
            print(i.file_size, i.compress_size, i.filename)
        for i in z.infolist():
            if i.filename.lower().endswith((".hdr", ".txt", ".md")) and i.file_size < 20000:
                print("---", i.filename)
                print(z.read(i).decode("utf8", "replace")[:1800])
                break

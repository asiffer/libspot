import ctypes
import inspect
import struct
import sys
import tempfile
import weakref
from unittest import TestCase, main, skipIf

import libspot  # type:ignore
import matplotlib.pyplot as plt
import numpy as np
from libspot import Spot  # type: ignore


class Test(TestCase):
    def test_version(self):
        print(libspot.__version__)

    def test_init(self):
        Spot(1e-6)

    @skipIf(
        ctypes.sizeof(ctypes.c_ulong) < ctypes.sizeof(ctypes.c_size_t),
        "max_excess is too small to overflow",
    )
    def test_init_overflow(self):
        # the size in bytes wraps around to 8
        max_excess = sys.maxsize // 4 + 2
        with self.assertRaises(MemoryError):
            Spot(1e-6, max_excess=max_excess)

        s = Spot(1e-6)
        s.fit(np.random.standard_normal(10_000))
        z = s.anomaly_threshold
        with self.assertRaises(MemoryError):
            s.__init__(1e-6, max_excess=max_excess)
        # the instance is still usable
        assert s.anomaly_threshold == z
        assert s.step(2 * z) == libspot.ANOMALY

    def test_globals(self):
        assert libspot.NORMAL == 0
        assert libspot.EXCESS == 1
        assert libspot.ANOMALY == 2

    def test_unpack(self):
        # structures packing format
        # see https://docs.python.org/3/library/struct.html
        UBEND_FLAT_PACKING_FORMAT = "LLdiP"
        PEAKS_FLAT_PACKING_FORMAT = "dddd" + UBEND_FLAT_PACKING_FORMAT
        TAIL_FLAT_PACKING_FORMAT = "dd" + PEAKS_FLAT_PACKING_FORMAT
        SPOT_FLAT_PACKING_FORMAT = "ddiidddLL" + TAIL_FLAT_PACKING_FORMAT
        s = Spot(1e-6)
        X = np.random.standard_normal(10_000)
        s.fit(X)
        out = struct.unpack(SPOT_FLAT_PACKING_FORMAT, s.raw())
        print(out)

    def test_members(self):
        s = Spot(q=1e-6, max_excess=1_000)
        X = np.random.standard_normal(100_000)
        s.fit(X)
        s.step(0.0)

        print("level:", s.level)
        print("t:", s.excess_threshold)
        print("z:", s.anomaly_threshold)
        print("Nt:", s.Nt)
        print("n:", s.n)
        print("gamma:", s.gamma)
        print("sigma:", s.sigma)

        print(s.as_dict())

    # def test_dump(self):
    #     s = Spot(1e-6, max_excess=1_000)
    #     X = np.random.standard_normal(100_000)
    #     s.fit(X)
    # print(s.dump())

    def test_excesses(self):
        max_excess = 800
        s = Spot(1e-6, level=0.98, max_excess=max_excess)
        X = np.random.standard_normal(100_000)
        s.fit(X)
        assert len(s.excesses()) == max_excess

    def test_subclass(self):
        class SubSpot(Spot):
            pass

        refs = []
        for i in range(1000):
            s = SubSpot(1e-6)
            s.attribute = {i}
            refs.append(weakref.ref(s.attribute))
            del s
        assert all(ref() is None for ref in refs)

    def test_doc(self):
        # print(Spot.fit.__text_signature__)
        print(inspect.signature(Spot))
        print(inspect.signature(Spot.fit))

    def test_as_dict(self):
        s = Spot(1e-6)
        X = np.random.standard_normal(30_000)
        s.fit(X)
        s.as_dict()

    def test_stream(self):
        s = Spot(1e-5, level=0.99, max_excess=20_000)
        s.fit(np.random.standard_normal(size=20_000))

        X = np.random.standard_normal(size=100_000)
        T = np.zeros(X.size)
        Ax = []
        Ay = []
        for i, x in enumerate(X):
            # x += 0.0001 * i
            r = s.step(x)
            if r == libspot.ANOMALY:
                Ax.append(i)
                Ay.append(x)
            # elif r == libspot.EXCESS:
            #     tail = s.as_dict()["tail"]
            #     peaks = tail["peaks"]
            #     ubend = peaks["container"]
            # print(
            #     tail["gamma"],
            #     tail["sigma"],
            #     peaks["e"],
            #     peaks["e2"],
            #     ubend["last_erased_data"],
            # )
            T[i] = s.anomaly_threshold

        print(np.min(T), np.max(T))
        plt.plot(X)
        plt.plot(T, ls="--", lw=2)
        plt.scatter(Ax, Ay, color="red")

        _, file = tempfile.mkstemp(suffix=".png")
        plt.savefig(file)
        print("Saving to", file)


if __name__ == "__main__":
    main()

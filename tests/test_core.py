"""Tests for Pünktli's pure functions (no network, no window).

    python -m unittest discover tests
"""

import importlib.machinery
import importlib.util
import io
import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _load_app():
    loader = importlib.machinery.SourceFileLoader("puenktli", os.path.join(ROOT, "puenktli.pyw"))
    spec = importlib.util.spec_from_loader("puenktli", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


pk = _load_app()
import updater  # noqa: E402


class Stops(unittest.TestCase):
    def setUp(self):
        self.stops = [(n, pk.tokens(n), " ".join(pk.tokens(n))) for n in
                      ("Zürich HB", "Zürich Oerlikon, Bahnhof Nord", "Bülach", "Regensdorf-Watt")]

    def test_umlauts_and_abbreviations(self):
        self.assertEqual(pk.find_stops(self.stops, "buelach")[0], "Bülach")
        self.assertEqual(pk.find_stops(self.stops, "oerlikon nord")[0],
                         "Zürich Oerlikon, Bahnhof Nord")

    def test_typo(self):
        self.assertIn("Regensdorf-Watt", pk.find_stops(self.stops, "regensdrof"))


class Parsing(unittest.TestCase):
    def test_board(self):
        d = {"category": "T", "number": "4", "operator": "VBZ    F", "to": "Zürich, Rehalp",
             "stop": {"departure": "2026-12-09T16:45:00+0100",
                      "prognosis": {"departure": "2026-12-09T16:47:00+0100"}}}
        p = pk.parse_board(d, "Zürich, Central")
        self.assertEqual(p["sig"], "Tram 4 → Zürich, Rehalp")  # saved watch lists use this
        self.assertEqual(p["delay"], 2)
        self.assertTrue(p["live"])
        self.assertEqual(p["badges"], [("tram", "4", "#11296F", "#FFFFFF", None)])

    def test_connection(self):
        sec = lambda cat, num, a, b, t: {  # noqa: E731
            "journey": {"category": cat, "number": num, "operator": "SBB"},
            "departure": {"station": {"name": a}, "departure": t, "prognosis": {}},
            "arrival": {"station": {"name": b}}}
        c = {"sections": [sec("S", "11", "Zürich Altstetten", "Zürich Hardbrücke",
                              "2026-12-09T16:54:00+0100"),
                          {"journey": None},
                          sec("S", "6", "Zürich Hardbrücke", "Regensdorf-Watt",
                              "2026-12-09T17:00:00+0100")],
             "to": {"arrival": "2026-12-09T17:12:00+0100"}}
        p = pk.parse_connection(c)
        self.assertEqual(p["sig"], "S11: Zürich Altstetten")
        self.assertEqual(p["lines"], "S11 › S6")
        self.assertEqual(p["minutes"], 18)
        self.assertEqual(p["transfers"], 1)
        self.assertFalse(p["live"])
        self.assertEqual([b[1] for b in p["badges"]], ["S11", "S6"])


class Badges(unittest.TestCase):
    def test_vbz_tram_has_its_colour_other_cities_do_not(self):
        self.assertEqual(pk.badge("T", "4", "VBZ    F")[2], "#11296F")
        self.assertEqual(pk.badge("T", "4", "SVB Auto"), ("tram", "T 4", None, pk.FG, None))

    def test_modes(self):
        self.assertEqual(pk.badge("B", "485", "PostAuto")[:2], ("bus", "B 485"))
        self.assertEqual(pk.badge("S", "11", "SBB")[:2], ("train", "S11"))
        self.assertEqual(pk.badge("IR", "36", "SBB")[1:3], ("IR 36", pk.SBB_RED))
        self.assertEqual(pk.badge("BAT", "", "ZSG")[0], "boat")


def _conn(legs, arr):
    """A journey-planner connection; legs = [(category, number, from, to, departure)]."""
    sections = [{"journey": {"category": c, "number": n, "operator": "VBZ"},
                 "departure": {"station": {"name": a}, "departure": f"2026-12-09T{t}:00+0100",
                               "prognosis": {}},
                 "arrival": {"station": {"name": b}}} for c, n, a, b, t in legs]
    return pk.parse_connection({"sections": sections,
                                "to": {"arrival": f"2026-12-09T{arr}:00+0100"}})


class Choosing(unittest.TestCase):
    """What a route trip lists, from the 17:16 connections Zürich Altstetten -> Regensdorf-Watt."""
    def setUp(self):
        self.direct = _conn([("B", "485", "Zürich Altstetten, Bahnhof N", "Regensdorf-Watt", "17:16")],
                            "17:36")
        self.detour = _conn([("B", "80", "Zürich Altstetten, Bahnhof", "Zürich, Tüffenwies", "17:16"),
                             ("B", "485", "Zürich, Tüffenwies", "Regensdorf-Watt", "17:18")], "17:36")
        self.s11 = _conn([("S", "11", "Zürich Altstetten", "Zürich Hardbrücke", "17:24"),
                          ("S", "6", "Zürich Hardbrücke", "Regensdorf-Watt", "17:33")], "17:48")
        self.items = [self.direct, self.detour, self.s11]

    def trip(self, **kw):
        return dict(pk.NEW_TRIP, **{"from": "Zürich Altstetten", "to": "Regensdorf-Watt"}, **kw)

    def test_detour_dropped(self):
        self.assertEqual(pk.visible(self.items, self.trip()), [self.direct, self.s11])

    def test_ticked_detour_goes_too(self):
        self.assertEqual(pk.visible(self.items, self.trip(watch=[self.detour["sig"]])), [])

    def test_a_faster_change_is_no_detour(self):
        self.assertFalse(pk.is_detour(self.s11, self.items))

    def test_direct_only(self):
        self.assertEqual(pk.visible(self.items, self.trip(direct=True)), [self.direct])

    def test_old_trips_without_the_setting(self):
        t = self.trip()
        del t["direct"]
        self.assertEqual(len(pk.visible(self.items, t)), 2)


def _dep(line_cat, num, dest, stop="Zürich, Central", t="10:07"):
    d = {"category": line_cat, "number": num, "operator": "VBZ", "to": dest,
         "stop": {"departure": f"2026-12-10T{t}:00+0100", "prognosis": {}}}
    return pk.parse_board(d, stop)


class StopBoards(unittest.TestCase):
    """Lines at a stop: per-stop ticks, by line or by line and direction."""
    def setUp(self):
        self.t4_hb = _dep("T", "4", "Zürich, Bahnhofstrasse/HB")
        self.t4_rehalp = _dep("T", "4", "Zürich, Rehalp", t="10:08")
        self.t3 = _dep("T", "3", "Zürich, Albisrieden")
        self.t4_elsewhere = _dep("T", "4", "Zürich, Bahnhofstrasse/HB", stop="Zürich, Bellevue")
        self.items = [self.t4_hb, self.t4_rehalp, self.t3, self.t4_elsewhere]

    def board(self, watch):
        return dict(pk.NEW_TRIP, mode="board", stops=["Zürich, Central"], watch=watch)

    def test_line_any_direction_at_this_stop_only(self):
        shown = pk.visible(self.items, self.board(["Zürich, Central | Tram 4"]))
        self.assertEqual(shown, [self.t4_hb, self.t4_rehalp])

    def test_line_and_direction(self):
        shown = pk.visible(self.items, self.board(["Zürich, Central | Tram 4 → Zürich, Rehalp"]))
        self.assertEqual(shown, [self.t4_rehalp])

    def test_0_2_0_ticks_still_match_at_any_stop(self):
        shown = pk.visible(self.items, self.board(["Tram 4 → Zürich, Bahnhofstrasse/HB"]))
        self.assertEqual(shown, [self.t4_hb, self.t4_elsewhere])

    def test_vehicle_filter_for_the_api(self):
        self.assertEqual(pk.board_transportations(["HB | Bus 31", "HB | S11 → Winterthur"]),
                         ["bus", "train"])
        self.assertEqual(pk.board_transportations(["HB | Funicular 1"]), ["cableway"])
        self.assertEqual(pk.board_transportations(["Bus 31 → Hegibachplatz"]), [])  # 0.2.0
        self.assertEqual(pk.board_transportations([]), [])

    def test_train_numbers_are_not_lines(self):
        self.assertEqual(pk.line_name("EC", "000019"), "EC")
        self.assertEqual(pk.line_name("IC", "1"), "IC1")
        self.assertEqual(pk.badge("IR", "36")[1], "IR 36")


class TrayText(unittest.TestCase):
    def test_linux_tooltip_is_latin1(self):
        old = pk.WINDOWS
        try:
            pk.WINDOWS = False
            t = pk.tray_text("Pünktli – S7 › IR 36 → Zürich ✓")
            t.encode("latin-1")  # must not raise
            self.assertIn("Pünktli - S7 > IR 36 -> Zürich", t)
            pk.WINDOWS = True
            self.assertEqual(pk.tray_text("a – b"), "a – b")
        finally:
            pk.WINDOWS = old


class TripWindow(unittest.TestCase):
    def test_window(self):
        t = dict(pk.NEW_TRIP, time="17:30", before=30, after=15)
        start, target, end = pk.trip_window(t, date(2026, 12, 9))
        self.assertEqual((start.hour, start.minute), (17, 0))
        self.assertEqual((end.hour, end.minute), (17, 45))

    def test_leave_colour(self):
        self.assertEqual(pk.leave_colour(10, 3, 3), pk.OK)
        self.assertEqual(pk.leave_colour(5, 3, 3), pk.WARN)
        self.assertEqual(pk.leave_colour(3, 3, 3), pk.LATE)


class Updater(unittest.TestCase):
    def test_versions(self):
        self.assertGreater(updater.parse_version("0.3.0"), updater.parse_version("0.2.0"))
        self.assertGreater(updater.parse_version("v0.10.0"), updater.parse_version("0.9.9"))

    def test_checksum(self):
        import hashlib
        data = b"hello"
        updater.verify_sha256(data, hashlib.sha256(data).hexdigest() + "  x.zip\n")
        with self.assertRaises(ValueError):
            updater.verify_sha256(b"other", hashlib.sha256(data).hexdigest() + "  x.zip\n")

    def test_unpack_refuses_escapes(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("../evil.txt", "x")
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            updater._unpack(buf.getvalue(), "a.zip", d)
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            link = tarfile.TarInfo("Puenktli/link")
            link.type, link.linkname = tarfile.SYMTYPE, "../../etc/passwd"
            t.addfile(link)
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            updater._unpack(buf.getvalue(), "a.tar.gz", d)

    def test_unpack_tar_keeps_execute_bit(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            info = tarfile.TarInfo("Puenktli/Puenktli")
            info.mode, info.size = 0o755, 2
            t.addfile(info, io.BytesIO(b"ok"))
        with tempfile.TemporaryDirectory() as d:
            updater._unpack(buf.getvalue(), "Puenktli-0.3.0-linux-x64.tar.gz", d)
            path = os.path.join(d, "Puenktli", "Puenktli")
            self.assertTrue(os.path.isfile(path))
            if os.name != "nt":
                self.assertTrue(os.stat(path).st_mode & 0o100)


if __name__ == "__main__":
    unittest.main()

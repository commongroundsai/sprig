import contextlib
import io
import unittest

from sprigrun.cli import main


def said(*words):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(words))
    return code, out.getvalue(), err.getvalue()


class Expression(unittest.TestCase):
    def test_short_and_long(self):
        self.assertEqual(said("-e", "1 + 2"), (0, "3\n", ""))
        self.assertEqual(said("--eval", "2 * (3 + 4)"), (0, "14\n", ""))

    def test_one_expression(self):
        for words in (("-e",), ("-e", "1", "2")):
            code, out, err = said(*words)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("-e takes one expression", err)

    def test_the_old_word_says_where_it_went(self):
        code, out, err = said("eval", "1 + 2")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("has become -e", err)

    def test_what_is_not_sprig_yet(self):
        code, out, err = said("-e", "1 +")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("not Sprig yet", err)


class Flags(unittest.TestCase):
    def test_the_old_words_say_where_they_went(self):
        for word, now in (("compile", "--compile"), ("fetch", "--fetch"), ("hash", "--hash"), ("verify", "--verify")):
            code, out, err = said(word, "x.sprig")
            self.assertEqual((code, out), (2, ""))
            self.assertIn(f"the word {word} has become {now}", err)
        for word in ("run", "run-ref"):
            code, out, err = said(word, "x.sprig")
            self.assertEqual((code, out), (2, ""))
            self.assertIn("no longer needed", err)

    def test_one_thing_at_a_time(self):
        code, out, err = said("--hash", "a.sprig", "b.sprig")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("one name and no arguments", err)
        code, out, err = said("--fetch", "/grove/fern.0")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("--fetch needs -o", err)


class Shape(unittest.TestCase):
    def test_only_the_shape_of_a_word_makes_it_a_reference(self):
        from sprigrun.source import is_reference
        address = "0" * 64 + "_12"
        for word in ("https://sprig.run/grove/fern.0", "http://127.0.0.1:8789/grove/fern.0", address,
                     "/sea/" + address, "/grove/fern.0", "/plot/alice.0/fern.7"):
            self.assertTrue(is_reference(word), word)
        for word in ("hello.sprig", "./hello.sprig", "fern.0", "grove/fern.0", "/tmp/fern.0", "0" * 63 + "_12",
                     "HTTPS://sprig.run/x", "ftp://sprig.run/x", ""):
            self.assertFalse(is_reference(word), word)

    def test_a_file_is_never_asked_of_a_server(self):
        code, out, err = said("fern.0", "--origin", "http://127.0.0.1:9")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("file or connection operation failed", err)
        self.assertNotIn("could not fetch", err)


class Unreachable(unittest.TestCase):
    def test_the_message_names_the_server_that_was_asked(self):
        import socket
        with socket.socket() as probe:                 # a loopback port that nothing listens on
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        code, out, err = said("/grove/hello.0", "--origin", f"http://127.0.0.1:{port}")
        self.assertEqual((code, out), (1, ""))
        self.assertIn(f"could not fetch source from http://127.0.0.1:{port} ", err)


if __name__ == "__main__":
    unittest.main()

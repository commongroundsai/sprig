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


class Unreachable(unittest.TestCase):
    def test_the_message_names_the_server_that_was_asked(self):
        import socket
        with socket.socket() as probe:                 # a loopback port that nothing listens on
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        code, out, err = said("run-ref", "/grove/hello.0", "--origin", f"http://127.0.0.1:{port}")
        self.assertEqual((code, out), (1, ""))
        self.assertIn(f"could not fetch source from http://127.0.0.1:{port} ", err)


if __name__ == "__main__":
    unittest.main()

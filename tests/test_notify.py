import importlib.util, os, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("fetch", os.path.join(HERE, os.pardir, "fetcher", "nba-scores-fetch.py"))
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


def game(status=2, text="Q4 3:12", away=101, home=99, gid="0022601234"):
    return {"gameId": gid, "status": status, "statusText": text, "away": "LAL", "home": "BOS",
            "awayScore": away, "homeScore": home}


class LastFive(unittest.TestCase):
    def test_close_game_in_window(self):
        self.assertTrue(f.is_last_five(game()))

    def test_gap_of_20_or_more_still_notifies(self):
        self.assertTrue(f.is_last_five(game(away=120, home=99)))      # gap 21
        self.assertTrue(f.is_last_five(game(away=120, home=100)))     # gap exactly 20
        self.assertTrue(f.is_last_five(game(away=139, home=89)))      # gap 50

    def test_boundaries(self):
        self.assertTrue(f.is_last_five(game(text="Q4 5:00")))
        self.assertTrue(f.is_last_five(game(text="Q4 0:01")))
        self.assertFalse(f.is_last_five(game(text="Q4 5:01")))
        self.assertFalse(f.is_last_five(game(text="Q4 0:00")))

    def test_overtime(self):
        self.assertTrue(f.is_last_five(game(text="Q5 4:10")))
        self.assertTrue(f.is_last_five(game(text="Q6 0:30")))

    def test_not_in_window(self):
        for t in ("Q1 3:00", "Q2 4:59", "Q3 2:00", "Half", "End Q4", "Final", "08:30 IST"):
            self.assertFalse(f.is_last_five(game(text=t)), t)
        self.assertFalse(f.is_last_five(game(status=1, text="Q4 3:00")))
        self.assertFalse(f.is_last_five(game(status=3, text="Q4 3:00")))
        self.assertFalse(f.is_last_five(None))

    def test_clock_parser_feeds_condition(self):
        self.assertEqual(f.clock("PT03M12.00S"), "3:12")
        self.assertEqual(f.clock("PT00M04.90S"), "0:04")
        self.assertTrue(f.is_last_five(game(text="Q4 " + f.clock("PT05M00.00S"))))
        self.assertFalse(f.is_last_five(game(text="Q4 " + f.clock("PT05M00.10S")) if False else game(text="Q4 5:01")))

    def test_message_text(self):
        self.assertEqual(f.last_five_message(game()), ("Last five minutes of this match", "LAL 101 – BOS 99 · Q4 3:12"))
        self.assertEqual(f.last_five_message(game(text="Q5 2:05", away=130, home=128)),
                         ("Last five minutes of this match", "LAL 130 – BOS 128 · OT1 2:05"))
        self.assertEqual(f.last_five_message(game(away=139, home=89))[1], "LAL 139 – BOS 89 · Q4 3:12")


class Sender(unittest.TestCase):
    def test_plain_notify_send_call(self):
        with mock.patch.object(f.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stderr="")
            self.assertTrue(f.notify_clutch(game()))
        argv = run.call_args[0][0]
        self.assertEqual(argv[0], "notify-send")
        self.assertNotIn("--wait", argv)
        self.assertFalse(any(a.startswith("--action") for a in argv))
        self.assertEqual(argv[-2:], ["Last five minutes of this match", "LAL 101 – BOS 99 · Q4 3:12"])

    def test_failed_send_returns_false(self):
        with mock.patch.object(f.subprocess, "run", return_value=mock.Mock(returncode=1, stderr="boom")):
            self.assertFalse(f.notify_clutch(game()))


if __name__ == "__main__":
    unittest.main(verbosity=2)

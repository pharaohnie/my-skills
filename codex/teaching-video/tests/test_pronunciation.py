import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import doubao
from pronunciation import review, restore

class ReadingTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"pronunciation.json"
        self.rules=[dict(context="银行",pinyin="yin2 hang2"),
                    dict(context="运行",pinyin="yun4 xing2"),
                    dict(context="银行",pinyin="yin2 hang2",voice="a",spoken="银航")]
        self.save()

    def save(self):
        self.path.write_text(json.dumps(dict(entries=self.rules)),encoding="utf8")

    def test_context(self):
        plan=review("银行运行",self.path,"a")
        self.assertFalse(plan["pending"])
        self.assertEqual(plan["spoken"],"银航运行")
        self.assertEqual(review("银行运行",self.path,"b")["spoken"],"银行运行")
        self.assertTrue(review("行",self.path,"a")["pending"])
        self.assertEqual([r["text"] for r in restore([dict(text="银"),dict(text="航运行")],plan)],["银","行运行"])
        with self.assertRaises(ValueError):
            restore([dict(text="银行运行")],plan)

    def test_hints(self):
        issues=review("测量重量",None,"a")["pending"]
        self.assertEqual([x["reading"] for x in issues],["ce4 liang2","zhong4 liang4"])

    def test_invalid(self):
        for rule in [self.rules[0],dict(context="行运",pinyin="xing2 yun4"),
                     dict(context="行走",pinyin="xing zou"),dict(context="行走",pinyin="xing2 zou3",spoken="形走")]:
            self.rules.append(rule)
            self.save()
            with self.assertRaises(ValueError):
                review("银行运行",self.path,"a")
            self.rules.pop()

    def test_submit_resume(self):
        output=self.path.parent/"test.mp3"
        args=["doubao","--voice","a","--text","银行运行","-o",str(output)]
        with patch.object(doubao,"config",return_value={"ARK_API_KEY":"mock"}), patch.object(doubao,"post") as post, patch.object(doubao.time,"sleep"), patch.object(doubao.urllib.request,"urlopen") as url:
            with patch.object(sys,"argv",args), self.assertRaises(SystemExit):
                doubao.main()
            post.assert_not_called()
            post.side_effect=[{"task_id":"test"},TimeoutError()]
            with patch.object(sys,"argv",args+["--pronunciation",str(self.path)]), self.assertRaises(TimeoutError):
                doubao.main()
            self.assertEqual(post.call_args_list[0].args[1]["req_params"]["text"],"银航运行")
            post.side_effect=None
            post.return_value=dict(task_status=2,audio_url="https://example.invalid",
                                   sentences=[dict(startTime=0,endTime=1,text="银航运行")])
            url.return_value.__enter__.return_value.read.return_value=b"mock"
            with patch.object(sys,"argv",args[:3]+["--resume","test","--resume-plan",str(output.with_suffix(".reading.json")),"-o",str(output)]):
                doubao.main()
            self.assertIn("银行运行",output.with_suffix(".srt").read_text())

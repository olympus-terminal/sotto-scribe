"""Unit tests for the glossary-echo filter (synthetic strings only, no audio or model).

On a cough Whisper wrote back pieces of its glossary prompt ("repo.md", "CLAUDE.md")
into the terminal; is_prompt_echo must drop those and keep real dictation.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from transcriber_local import is_prompt_echo  # noqa: E402

PROMPT = ("Glossary: Claude Code, Claude, Anthropic, Opus, NOTES.md, CLAUDE.md, "
          "repo, git commit, terminal.")


class PromptEchoTests(unittest.TestCase):
    def test_glossary_only_output_is_echo(self):
        for text in ["repo.md", "CLAUDE.md", "Repo.md.", "CLAUDE.md CLAUDE.md CLAUDE.md",
                     "repo.md, CLAUDE.md, repo.md", "Glossary: Claude Code, Anthropic."]:
            self.assertTrue(is_prompt_echo(text, PROMPT), text)

    def test_real_dictation_is_kept(self):
        for text in ["Update the CLAUDE.md in this repo.", "Check the bash alias speak.",
                     "Thank you.", "Commit the changes to the repo please."]:
            self.assertFalse(is_prompt_echo(text, PROMPT), text)

    def test_empty_text_or_no_prompt(self):
        self.assertFalse(is_prompt_echo("", PROMPT))
        self.assertFalse(is_prompt_echo("...", PROMPT))
        self.assertFalse(is_prompt_echo("CLAUDE.md", None))


if __name__ == "__main__":
    unittest.main()

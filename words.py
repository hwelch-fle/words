# /// script
# requires-python = ">=3.13"
# dependencies = ["httpx"]
# ///

from pathlib import Path
from collections.abc import Iterator
from functools import lru_cache
import time
from typing import Any
import subprocess
try:
    from httpx import ReadTimeout, get
except ImportError:
    subprocess.run(['python', '-m', 'pip', 'install', 'httpx'])
    from httpx import ReadTimeout, get
from random import shuffle, choice
from string import ascii_lowercase
from argparse import ArgumentParser
import textwrap

class WordTree:
    word_dir = Path().home() / 'words'

    def __init__(self) -> None:
        self._word_file = WordTree.word_dir / 'words.txt'
        self._seen_file = WordTree.word_dir / 'seen.txt'
        self.words = load_words(self._word_file)
        self.seen = load_seen(self._seen_file)

    def clear_seen(self):
        self._seen_file.unlink()
        self.seen = load_seen(self._seen_file)

    def _mark_seen(self, *words: str) -> None:
        for word in words:
            if word not in self.seen:
                self._seen_file.open('at', newline='\n').write(f'\n{word}')
            self.seen.add(word)
        
    def find_matching(self, pfx: str = '', sfx: str = '') -> list[str]:
        return [w for w in self.words if w.startswith(pfx) and w.endswith(sfx) and w not in self.seen]

    def find_n(self, pfx: str = '', sfx: str = '', count: int = 5) -> Iterator[str]:
        possible_words = self.find_matching(pfx, sfx)
        shuffle(possible_words)
        valid_words = list[str]()
        for word in possible_words:
            self._mark_seen(word)

            # Skip compund words
            if '-' in word:
                continue

            # Skip words with numeric characters
            if any(c.isdigit() for c in word):
                continue

            # Ignore words with no definition
            if not self.has_definition(word):
                continue

            # Mark all forms of a word as seen
            self._mark_seen(*get_forms(get_info(word)))

            valid_words.append(word)
            yield word
            if len(valid_words) == count:
                break

    def has_definition(self, word: str) -> bool:
        return get_info(word) is not None

    def box(self, word: str) -> str:
        width = len(word)
        bar = '─' * width
        return (
            f'╭{bar}╮\n'
            f'│{word}│\n'
            f'╰{bar}╯'
        )

    def define(self, word: str) -> str:
        info = get_info(word)
        if info is None:
            return f'{self.box(word.capitalize())}\n\tNO DEFINITION AVAILABLE'

        lines = [self.box(f'{word.capitalize()}')]
        lines.append(info['source']['url'])
        for m_idx, entry in enumerate(get_entries(info), start=1):
            lines.append(f'{m_idx}) {str(entry['partOfSpeech'])}')
            for d_idx, sense in enumerate(get_senses(entry), start=1):
                lines.append(f'\t{m_idx}.{d_idx}) {sense['definition']}')
                if 'examples' in sense:
                    lines.extend([f'\t\texample: "{example}"' for example in sense['examples']])
                if 'quotes' in sense:
                    for quote in sense['quotes']:
                        lines.append(f'\t\tquote: «{quote['text']}»')
                        lines.append(f'\t\t\t-{quote['reference']}"')
        return '\n'.join(
            [lines[0]] + 
            [wrapped_line for line in lines[1:]
            for wrapped_line in textwrap.wrap(line, tabsize=4, subsequent_indent=('\t' * (line.count('\t'))))]
        )


@lru_cache
def load_words(word_file: Path) -> list[str]:
    if not word_file.exists():
        word_file.parent.mkdir(exist_ok=True, parents=True)
        word_file.write_bytes(get('https://raw.githubusercontent.com/dwyl/english-words/refs/heads/master/words.txt').read())
    return list(map(str.strip, open(word_file, 'rt').readlines()))

@lru_cache
def load_seen(seen_file: Path) -> set[str]:
    if not seen_file.exists():
        seen_file.parent.mkdir(exist_ok=True, parents=True)
        seen_file.touch()
    return set(map(str.strip, open(seen_file, 'rt').readlines()))

@lru_cache
def get_info(word: str, _retries: int = 3) -> dict[str, Any] | None:
    try:
        resp = get(f'https://freedictionaryapi.com/api/v1/entries/en/{word}')
    except ReadTimeout:
        if _retries > 0:
            time.sleep(0.5)
            print('waiting...', end='\r')
            return get_info(word, _retries-1)
        else:
            raise

    if not resp.is_success:
        return None
    data: dict[str, Any] = resp.json()
    if not data:
        return None
    if not data['entries']:
        return None
    return data

def get_origin(definition: dict[str, Any]) -> str:
    return definition['origin']

def get_entries(info: dict[str, Any]) -> list[dict[str, Any]]:
    return info['entries']

def get_senses(entry: dict[str, Any]) -> list[dict[str, Any]]:
    return [sense for sense in entry['senses']]

def get_part_of_speech(entry: dict[str, str]) -> str:
    return entry['partOfSpeech'].capitalize()

def get_forms(info: dict[str, Any] | None) -> set[str]:
    return {form['word'] for entry in info['entries'] for form in entry['forms']} if info else set()

def main(cmd: str = '') -> None:
    wt = WordTree()
    command_args = cmd.split()

    prefix = None
    suffix = None
    count = 1

    for arg in command_args:
        if arg.isdigit():
            count = int(arg)
            continue

        if arg == 'clear':
            wt.clear_seen()
            print('cleared seen words list')
            continue

        if not prefix:
            prefix = arg
        elif not suffix:
            suffix = arg

    if not command_args:
        parser = ArgumentParser(prog='python words.py')
        parser.add_argument('--prefix',
                            default=None,
                            type=str,
                            help='Optional prefix for words to get',
        )
        parser.add_argument('--suffix',
                            default=None,
                            type=str,
                            help='Optional suffix for words to get',
        )
        parser.add_argument('--count',
                            default=1,
                            type=int,
                            help='Number of words to get'
        )
        parser.add_argument('--clear',
                            action='store_true',
                            help='Reset the seen words list',
        )
        ns = parser.parse_args()

        if ns.clear:
            wt.clear_seen()
            if not ns.prefix:
                return
        count = ns.count
        prefix = ns.prefix
        suffix = ns.suffix

    if not prefix and not suffix:
        prefix = choice(ascii_lowercase)
        suffix = ''
    else:
        prefix = prefix or ''
        suffix = suffix or ''

    for word in wt.find_n(pfx=prefix, sfx=suffix, count=count):
        print(wt.define(word))
    print('-' * 70)


if __name__ == "__main__":
    main()
    print('random')
    print('-' * 70)
    while (cmd := input()) not in ['stop', 'quit', 'q', 'done', 'exit', '', None]:
        print('-' * 70)
        main(cmd)
    

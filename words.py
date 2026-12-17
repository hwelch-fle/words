# /// script
# requires-python = ">=3.13"
# dependencies = ["httpx"]
# ///

import json
from pathlib import Path
from pprint import pformat
import sys
from collections.abc import Iterator
from typing import Any, Protocol
from random import shuffle, choice
from string import ascii_lowercase
from argparse import ArgumentParser
import textwrap
from uuid import uuid4

try:
    from httpx import Client, HTTPTransport
except ImportError:
    import subprocess
    subprocess.run(['python', '-m', 'pip', 'install', 'httpx'])
    from httpx import Client, HTTPTransport

type WordInfo = dict[str, Any]
type Entry = dict[str, Any]
type Origin = dict[str, Any]
type Sense = dict[str, Any]
type Forms = list[str]
type PartOfSpeech = str


def box(word: str) -> str:
    width = len(word)
    bar = '─' * width
    return (
        f'╭{bar}╮\n'
        f'│{word}│\n'
        f'╰{bar}╯'
    )


class APIParser(Protocol):
    def __init__(self):
        self.url: str
        self.client: Client
        self.cache: dict[str, WordInfo | None]

    def get_info(self, word: str) -> WordInfo:
        """Get the base info (raw) from the dictionary API provider"""
        ...
    def get_entries(self, word: str) -> list[Entry]:
        """Get a list of definition entries for the word from the"""
        ...
    def get_url(self, word: str) -> str:
        """Get a url for the info source"""
        ...
    def get_forms(self, word: str) -> set[str]:
        """Get alternate forms of the word"""
        ...
    def get_part_of_speech(self, entry: Entry) -> str:
        """Get the part of speech for the definition entry"""
        ...
    def get_senses(self, entry: Entry) -> list[Sense]:
        """get the senses for each definition entry"""
        ...
    def has_definition(self, word: str) -> bool:
        """Determine if the word has a definition from the API"""
        ...
    def raw_define(self, word: str) -> list[str]:
        """Raw lines of the definntion"""
        ...
    def define(self, word: str) -> str:
        """Return a formatted definition string for the word using the API"""
        ...


class FreeDictionaryAPI:
    def __init__(self):
        self.url = 'https://freedictionaryapi.com/api/v1/entries/en/'
        self.client = Client(base_url=self.url, transport=HTTPTransport(retries=3))
        self.cache = dict[str, WordInfo | None]()

    def get_info(self, word: str) -> WordInfo:
        if word not in self.cache:
            resp = self.client.get(word)
            if resp.is_success:
                self.cache[word] = resp.json()
            else:
                self.cache[word] = None
        return self.cache.get(word) or {}

    def get_entries(self, word: str) -> list[Entry]:
        info = self.get_info(word)
        return [e for e in info.get('entries', [])]

    def get_url(self, word: str) -> str:
        info = self.get_info(word)
        return info.get('source', {}).get('url', '')

    def get_forms(self, word: str) -> set[str]:
        info = self.get_info(word)
        return {
            form['word'] for entry in info.get('entries', [])
            for form in entry.get('forms', [])
        }

    def get_part_of_speech(self, entry: Entry) -> str:
        return entry.get('partOfSpeech', '')

    def get_senses(self, entry: Entry) -> list[Sense]:
        return [sense for sense in entry.get('senses', [])]

    def has_definition(self, word: str) -> bool:
        return bool(self.get_info(word).get('entries'))

    def _textwrap(self, line: str) -> str:
        current_indent = ('\t' * (line.count('\t')))
        return '\n'.join(textwrap.wrap(line, tabsize=4, subsequent_indent=current_indent))

    def raw_define(self, word: str) -> list[str]:
        info = self.get_info(word)
        if not info:
            return [f'{box(word.capitalize())}', '\tNO DEFINITION AVAILABLE']

        lines = [box(f'{word.capitalize()}')]
        lines.append(self.get_url(word))
        for m_idx, entry in enumerate(self.get_entries(word), start=1):
            lines.append(f'{m_idx}) {self.get_part_of_speech(entry)}')
            for d_idx, sense in enumerate(self.get_senses(entry), start=1):
                lines.append(f'\t{m_idx}.{d_idx}) {sense.get('definition', 'NO DEFINITION AVAILABLE')}')
                for example in sense.get('examples', []):
                    lines.append(f'\t\texample: "{example}"')
                for quote in sense.get('quotes', []):
                    lines.append(f'\t\tquote: «{quote.get('text', '--')}»')
                    lines.append(f'\t\t\t-{quote.get('reference', '--')}"')
        return lines

    def define(self, word: str) -> str:
        word_, *lines = self.raw_define(word)
        return '\n'.join([word_, *[self._textwrap(line) for line in lines[1:]]])


class WordTree:
    word_dir = Path().home() / 'words'

    def __init__(self, api: type[APIParser] = FreeDictionaryAPI) -> None:
        self._word_file = WordTree.word_dir / 'words.txt'
        self._seen_file = WordTree.word_dir / 'seen.txt'
        self.api = api()
        self.words = self.load_words()
        self.seen = self.load_seen()

    def load_words(self) -> list[str]:
        if not self._word_file.exists():
            self._word_file.parent.mkdir(exist_ok=True, parents=True)
            self._word_file.write_bytes(
                self.api.client.get(
                    'https://raw.githubusercontent.com/dwyl/english-words/refs/heads/master/words.txt'
                ).read()
            )
        return list(map(str.strip, open(self._word_file, 'rt').readlines()))

    def load_seen(self) -> set[str]:
        if not self._seen_file.exists():
            self._seen_file.parent.mkdir(exist_ok=True, parents=True)
            self._seen_file.touch()
        return set(map(str.strip, open(self._seen_file, 'rt').readlines()))

    def clear_seen(self) -> int:
        self._seen_file.unlink()
        count = len(self.seen)
        self.seen = self.load_seen()
        return count

    def _mark_seen(self, *words: str) -> None:
        for word in words:
            if word.lower() not in self.seen:
                self._seen_file.open('at', newline='\n').write(f'\n{word.lower()}')
            self.seen.add(word.lower())

    def find_matching(self, pfx: str = '', sfx: str = '') -> list[str]:
        return [
            w for w in self.words
            if w.lower().startswith(pfx) and w.lower().endswith(sfx)
            and w not in self.seen
        ]

    def is_valid(self, word: str) -> bool:
        return (
            '-' not in word
            and not any(c.isdigit() for c in word)
            and self.api.has_definition(word)
        )

    def find_n(self, pfx: str = '', sfx: str = '', count: int = 5) -> Iterator[str]:
        possible_words = self.find_matching(pfx, sfx)
        shuffle(possible_words)
        valid_words = list[str]()
        for word in possible_words:
            self._mark_seen(word)
            self._mark_seen(*self.api.get_forms(word))
            if not self.is_valid(word):
                continue
            valid_words.append(word)
            yield word
            if len(valid_words) == count:
                break

    def define(self, word: str) -> str:
        return self.api.define(word)


def get_examples(sense: Sense) -> str:
    lines = list[str]()
    for example in sense.get('examples', []):
        lines.append(f'\t\texample: "{example}"')
    return '\n'.join(lines)
    
def get_quotes(sense: Sense) -> str:
    lines = list[str]()
    for quote in sense.get('quotes', []):
        lines.append(f'\t\tquote: «{quote.get('text', '--')}»')
        lines.append(f'\t\t\t-{quote.get('reference', '--')}"')
    return '\n'.join(lines)        

def format_card(word: str) -> dict[str, Any]:
    api = wt.api
    entries = api.get_entries(word)
    wiki_button: dict[str, Any] = {'widgets': [
        {'buttonList': {'buttons': [
            {'text': 'Open Definition', 'onClick': {'openLink': {'url': api.get_url(word)}}}
        ]}}
    ]}
    definitions: list[dict[str, Any]] = [
        {
            'header': f'{i}) {api.get_part_of_speech(entry)}',
            'collapsible': True,
            'uncollapsibleWidgetsCount': len(api.get_senses(entry)),
            'widgets': [
                {
                    'textParagraph': {
                        'text': f'{i}.{j}) {
                            '\n'.join(
                                [sense.get('definition', '--'), get_examples(sense),  get_quotes(sense)]
                            )}',
                        'maxLines': 10
                    }
                }
                for j, sense in enumerate(api.get_senses(entry), start=1)
            ]
        }
        for i, entry in enumerate(entries, start=1)
    ]
    return {'cardsV2': [{'cardId': f'wotd-{uuid4()}',
        'card': {
            'header': { 'title': word.capitalize() },
            'sections': [wiki_button] + [definitions]
        }
    }]}


def send_wotd_to_hook(url: str) -> None:
    while not (word := next(wt.find_n(choice(ascii_lowercase), count=1), None)):
        pass
    # definition = f'```{wt.define(word)}```'
    wt.api.client.post(
        url,
        json=format_card(word),
        headers={"Content-Type": "application/json; charset=UTF-8"}
    )


# Global so each session shares cache
wt = WordTree()


def main(cmd: str = '') -> None:
    command_args = cmd.split()

    prefix = None
    suffix = None
    exact = None
    count = 1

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
    parser.add_argument('--exact',
                        default=None,
                        type=str,
                        help='Find the definition of an exact word (ignores all other options)'
    )
    parser.add_argument('--raw',
                        default=None,
                        type=str,
                        help='Get the raw API response for the following word (ignores all other options)'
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
    parser.add_argument('--send',
                        type=str,
                        help='Send a Google Chat webhook post'
    )

    exact_mode = False
    raw_mode = False
    for arg in command_args:
        if arg.isdigit():
            count = int(arg)
            continue

        if exact_mode:
            exact = arg
            break

        if raw_mode:
            exact = arg
            break

        if arg == '!exact':
            exact_mode = True
            continue

        if arg == '!raw':
            raw_mode = True
            continue

        # help command
        if arg == '!help':
            # parser.print_help()
            print(
                '-- live mode --\n'
                'usage: [pfx] [sfx] [count]\n'
                '\tthe first string encountered will be used as the prefix.\n'
                '\tthe second string will be used as a suffix.\n'
                '\tadditional strings are ignored unless they are commands.\n'
                '\tthe last number encountered will be used as the count.\n'
                'commands:\n'
                '\t!help: display this message\n'
                '\t!quit: exit the app\n'
                '\t!clear: clear the seen words list\n'
                '\t!exact: get the definition of the exact word following this command (ignores all other commands)\n'
                '\t!raw: return the raw response from the API for the following word (ignores all other commands)\n'
            )
            break

        # clear command
        if arg == '!clear':
            count = wt.clear_seen()
            print(f'cleared {count} words from seen list')
            continue

        # skip commands
        if arg.startswith('!'):
            continue

        if not prefix:
            prefix = arg
        elif not suffix:
            suffix = arg

    ns = None
    if not command_args:
        ns = parser.parse_args()
        if ns.clear:
            count = wt.clear_seen()
            if not ns.prefix:
                return

        if ns.send:
            send_wotd_to_hook(ns.send)
            return

        count = ns.count
        prefix = ns.prefix
        suffix = ns.suffix
        exact = ns.raw or ns.exact
        raw_mode = bool(ns.raw)
        exact_mode = bool(ns.exact)
        if raw_mode and exact:
            print(json.dumps(wt.api.get_info(exact)))

    if not prefix and not suffix and '!help' not in command_args:
        prefix = choice(ascii_lowercase)
        suffix = ''
    else:
        prefix = prefix or ''
        suffix = suffix or ''

    if exact:
        if not raw_mode:
            print(wt.define(exact))
        else:
            print(pformat(wt.api.get_info(exact), indent=2))

    elif '!' not in cmd:
        for word in wt.find_n(pfx=prefix, sfx=suffix, count=count):
            print(wt.define(word))

    # Only start repl loop if no flags are passed
    if len(sys.argv) == 1 and sys.stdout.isatty():
        print('-' * 70)
        print('random')
        print('-' * 70)
        print('type !help for a list of commands')
        while (cmd := input('> ')) not in ['!stop', '!quit', '!q', '!done', '!exit']:
            print('-' * 70)
            main(cmd)

    raise SystemExit(0)


if __name__ == "__main__":
    main()

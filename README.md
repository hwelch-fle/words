## Words
Get random word definitions

## Sources
`freedictionaryapi.com`

## Usage
```
usage: python words.py [-h] [--prefix PREFIX] [--suffix SUFFIX] [--count COUNT] [--clear]

options:
  -h, --help       show this help message and exit
  --prefix PREFIX  Optional prefix for words to get
  --suffix SUFFIX  Optional suffix for words to get
  --count COUNT    Number of words to get
  --clear          Reset the seen words list
```
```
$ python words.py --prefix ab --suffix g --count 2
╭─────────╮
│Abducting│
╰─────────╯
https://en.wiktionary.org/wiki/abducting
1) verb
    1.1) present participle and gerund of abduct
╭────────────╮
│Abbreviating│
╰────────────╯
https://en.wiktionary.org/wiki/abbreviating
1) verb
    1.1) present participle and gerund of abbreviate
```
## Build
`pyinstaller --onefile .\words.py`
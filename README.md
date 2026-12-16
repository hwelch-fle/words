## Words
Get random word definitions

## Sources
`freedictionaryapi.com`

## Usage
### Command Line Mode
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

### Interactive Mode
```
usage: [pfx] [sfx] [count]
        the first string encountered will be used as the prefix.
        the second string will be used as a suffix.
        additional strings are ignored unless they are commands.
        the last number encountered will be used as the count.
commands:
        !help: display this message
        !quit: exit the app
        !clear: clear the seen words list
        !exact: get the definition of the exact word following this command (ignores all other commands)
        !raw: return the raw response from the API for the following word (ignores all other commands)
```
```
╭───────╮
│Sextons│
╰───────╯
https://en.wiktionary.org/wiki/sextons
1) noun
    1.1) plural of sexton
----------------------------------------------------------------------
random
----------------------------------------------------------------------
type !help for a list of commands
> 
```
## Build
`pyinstaller --onefile .\words.py`
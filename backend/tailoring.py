"""Describe documented work in job terminology without generating new claims."""
import re


def clarify_evidence(sections, requirements):
    wanted = {row['skill'] for row in requirements if row['level'] != 'Applied'}
    notes = []
    output = list(sections)
    for index, section in enumerate(sections):
        lines = section.splitlines(keepends=True)
        heading = lines[0].strip().rstrip(':').casefold()
        for pos, line in enumerate(lines[1:], 1):
            text = ' '.join(line.casefold().split())
            if re.search(r'\b(?:no|not|never|without|planned|proposed|future|tutorial|coursework|'
                         r'learned|learnt|learning about|training|interests?|studying|aspiring|simulated)\b', text):
                continue
            if heading == 'projects':
                match = re.match(r'(.{1,140}?\s[—–]\s+)(.+)', line)
                if not match:
                    continue
                # Require the tools and task to appear together in one project.
                rules = [
                    ('Data science', (r'\b(?:predict\w*|classif\w*|regression|forecast\w*)\b',
                                      r'\b(?:machine learning|scikit-learn|sklearn)\b', r'\b(?:python|pandas)\b')),
                    ('Data analysis', (r'\b(?:analytics|analysis)\b', r'\b(?:sql|pandas|excel)\b')),
                    ('Computer vision', (r'\b(?:image|object|facial|face)\b', r'\b(?:opencv|yolov\d+)\b')),
                    ('NLP', (r'\b(?:sentiment|text|language)\b', r'\b(?:nltk|spacy|tf-idf)\b')),
                ]
                for label, patterns in rules:
                    if label in wanted and all(re.search(pattern, text) for pattern in patterns):
                        lines[pos] = match[1] + label + ' project using ' + line[match.start(2):]
                        notes.append((label, match[1].strip(' \t—–')))
                        wanted.remove(label)
                        break
            elif heading in {'experience', 'work experience', 'professional experience'}:
                board = re.search(r'\b(?:esp32(?:-cam)?|stm32|arduino|atmega328p)\b', line, re.I)
                if ('Embedded systems' in wanted and board and
                        re.search(r'\b(?:created|built|developed|implemented|designed|assisted)\b', text) and
                        re.search(r'\b(?:integrat\w*|interfac\w*|connect\w*)\s+(?:with|to)\b', text)):
                    prefix = re.match(r'[ \t]*(?:[•◦▪‣*-]\s+)?', line).end()
                    lines[pos] = line[:prefix] + 'Embedded systems project: ' + line[prefix:]
                    notes.append(('Embedded systems', 'documented integration with ' + board[0]))
                    wanted.remove('Embedded systems')
        section = ''.join(lines)
        # Categorize tools already in a technical list. Never assign them to
        # a project, or move them out of an interest or learning statement.
        if (heading in {'skills', 'technical skills', 'skills & interests', 'skills and interests'}
                and 'Data visualization' in wanted):
            match = re.search(r'(?ims)^[ \t]*technical(?: skills)?[ \t]*:[ \t]*(.+?)(?=^\s*[\w &]+:|\Z)', section)
            if match:
                items = [' '.join(item.split()) for item in match[1].strip().split(',')]
                tools = [item for item in items if re.fullmatch(
                    r'(?:matplotlib|seaborn|tableau|power bi|plotly)(?:\s*\((?:beginner|intermediate|advanced|basic)\))?', item, re.I)]
                if tools and len(items) > len(tools) and all(
                        re.fullmatch(r'[\w+.#/-]+(?: [\w+.#/-]+){0,2}(?:\s*\([\w -]+\))?', item)
                        and not re.search(r'\b(?:no|not|learned|learnt|interested|studying|without)\b|^(?:currently )?learning\b', item, re.I)
                        for item in items):
                    rest = ', '.join(item for item in items if item not in tools)
                    grouped = ', '.join(tools)
                    section = (section[:match.start(1)] + rest + '\nData visualization tools: ' +
                               grouped + '\n' + section[match.end():].lstrip('\r\n')).rstrip('\r\n')
                    notes.append(('Data visualization tools', grouped))
                    wanted.remove('Data visualization')
        output[index] = section
    return output, notes

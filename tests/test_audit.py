import contextlib
import datetime
import doctest
import importlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from si_emso_validation_claim_audit.audit import claims, evidence, prose
from si_emso_validation_claim_audit.phrases import EMSOVALIDATION, NOEMSOVALIDATION, GENERIC_NAMES, README_PROSE_BAN

ROOT = Path(__file__).resolve().parents[1]
EXTRACT = Path('/home/hatch/workspace/autonomous-2026-10-24/.r365-extract')
PROBES = ('0101006500006', '0101006500007', '9999999999999', '0000000000000', '010100650000A', '010100650000', '1503955501239', '01010065000061')
VALID = PROBES[0]
FULLWIDTH = ''.join(chr(0xFF10 + int(c)) for c in VALID)
ARABIC = ''.join(chr(0x660 + int(c)) for c in VALID)
HAZARD_LEAD = 'The bare wording below is deliberately an EMSOVALIDATION wording:'
PHRASE_HAZARDS = (
    ('validate emso', 'In tool docs it almost always names judging whether a string passes an EMŠO shape, but it can also name checking a person record in a registry, not a number judgement, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso validation', 'In tool docs it almost always names judging whether a string passes an EMŠO shape, but it can also name a validation feature listed in a roadmap, not one the tool implements, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso validator', "It almost always names software which judges whether strings pass an EMŠO shape, but it can also name a hosted web page that checks a pasted value, not the tool's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('emso check', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name a check on a person record, not a number judgement, so a doc that means that is a false positive the tool flags for a human.'),
    ('check emso', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('verify emso', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name confirming that a displayed number belongs to the right person, a visual step rather than a judgement about the string, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso verification', "It almost always names judging whether a string passes an EMŠO shape, but it can also name a sentence produced by a platform that runs the check — an external service showing a validity result at ingest time — not by the tool's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('validate emso format', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso format validation', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name a spec section with no validation code behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('valid emso', 'It almost always names a string that passed a validity judgement, but it can also name example output text in docs, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso is valid', 'It almost always names the outcome of a validity judgement, but it can also name example output text in docs, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso is invalid', 'It almost always names the outcome of a validity judgement, but it can also name example error text in docs, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso validity', 'It almost always names whether a string passes an EMŠO shape, but it can also name a config flag or a column name, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso checker', "It almost always names software which judges whether strings pass an EMŠO shape, but it can also name a hosted web page that checks a pasted value, not the tool's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('validate emso number', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso number validation', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name a validation feature listed in a roadmap, not one the tool implements, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso number validator', "It almost always names software which judges whether strings pass an EMŠO shape, but it can also name a hosted web page that checks a pasted value, not the tool's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('validate si emso', 'It almost always names judging whether a string passes a Slovenian number shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('si emso validation', 'It almost always names judging whether a string passes a Slovenian number shape, but it can also name a spec section with no validation code behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('emso code validation', 'It almost always names judging whether a string passes an EMŠO shape, but it can also name a validation feature listed in a roadmap, not one the tool implements, so a doc that means that is a false positive the tool flags for a human.'),
)
TERM_HAZARDS = (
    'The bare term "emso" alone is NOT an EMSOVALIDATION wording: it names the number itself and a Slovenian identity code entry, not a judgement about it — and the letters "si" also appear inside "visit" and "music" and "simple" and "basic" and the Spanish and Italian word "si" — so a doc that only ever says "emso" with no validation verb is not a claim this tool flags.',
    'The bare term "EMŠO" alone is NOT an EMSOVALIDATION wording: it names the number itself, not a judgement about it — and the letters "emšo" never match the ASCII wording "emso", because the matcher is ASCII-only — so a doc that only ever says "EMŠO" with no validation verb is not a claim this tool flags.',
    'The bare term "slovenian unique master citizen number" alone is NOT an EMSOVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "slovenian unique master citizen number" with no validation verb is not a claim this tool flags.',
    'The bare term "EMŠO number" alone is NOT an EMSOVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "EMŠO number" with no validation verb is not a claim this tool flags.',
    'The bare term "unique master citizen number" alone is NOT an EMSOVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "unique master citizen number" with no validation verb is not a claim this tool flags.',
    'The bare term "check digit" alone is NOT an EMSOVALIDATION wording: it names the digit itself, not a judgement about it, so a doc that only ever says "check digit" with no validation verb is not a claim this tool flags.',
    'The bare term "serial" alone is NOT an EMSOVALIDATION wording: it names the three digits inside an EMŠO, not a judgement about a number, so a doc that only ever says "serial" with no validation verb is not a claim this tool flags.',
    'The bare term "mod 11" alone is NOT an EMSOVALIDATION wording: it names a check-digit arithmetic, not a judgement about an EMŠO, so a doc that only ever says "mod 11" with no EMŠO verb is not a claim this tool flags.',
    'The bare term "region code" alone is NOT an EMSOVALIDATION wording: it names the two digits inside an EMŠO, not a judgement about a number, so a doc that only ever says "region code" with no validation verb is not a claim this tool flags.',
)
SWEEP = {
    'ch.esr': (0,), 'ec.ruc': (0, 1), 'li.peid': (0, 1, 5), 'mk.edb': (0, 2, 3, 6),
    'si.emso': (0, 6), 'md.idno': (1, 3), 'gs1_128': (2, 3), 'jp.cn': (2,),
    'verhoeff': (2,), 'co.nit': (3, 6), 'damm': (3, 7), 'ean': (3,), 'fr.nif': (3,),
    'luhn': (3, 5), 'pt.cc': (3, 5), 'fi.veronumero': (5,), 'iso7064.mod_11_2': (5,),
    'pk.cnic': (6,), 'imei': (7,), 'meid': (7,),
}
EMPTY_SWEEP = ('si.ddv', 'si.maticna', 'us.ssn', 'de.stnr', 'gt.nit', 'lt.asmens', 'ru.inn', 'iso7064.mod_37_36', 'iso7064.mod_11_10', 'iso7064.mod_97_10', 'iso7064.mod_37_2', 'cr.cr', 'jp.in_', 'kr.brn', 'gb.nhs', 'gb.vat', 'gb.utr', 'sg.uen', 'us.rtn', 'ro.cf', 'ro.cui', 'th.pin', 'th.tin', 'th.moa', 'ar.cbu', 'ar.cuit', 'ar.dni', 'fr.nir', 'fr.siren', 'fr.siret', 'be.nn', 'es.ccc', 'es.iban', 'ca.sin', 'fi.hetu', 'de.idnr', 'hr.oib', 'dk.cvr', 'ua.edrpou', 'in_.aadhaar', 'stdnum.iban')
HAND_FULL = r'''import re
import datetime
WEIGHTS = (7, 6, 5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
PATTERN = re.compile(r'^\d{13}$')
def check(number):
    if not PATTERN.match(number):
        return False
    total = sum(int(d) * w for d, w in zip(number, WEIGHTS))
    digit = str(-total % 11 % 10)
    datetime.date(2000 + int(number[4:7]), int(number[2:4]), int(number[0:2]))
    return number[-1] == digit
'''
HAND_EXPLICIT = r'''import re
from datetime import date
WEIGHTS = [7, 6, 5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
def check(number):
    if len(number) != 13:
        return False
    total = 0
    for d, w in zip(number, WEIGHTS):
        total += int(d) * w
    digit = 11 - total % 11
    if digit in (10, 11):
        digit = 0
    date(2000 + int(number[4:7]), int(number[2:4]), int(number[0:2]))
    return number[-1] == str(digit)
'''

class AuditTests(unittest.TestCase):
    def test_1_phrases(self):
        for actual, filename, count in ((EMSOVALIDATION, 'yes', 50), (NOEMSOVALIDATION, 'no', 24), (GENERIC_NAMES, 'generic', 24)):
            with self.subTest(filename=filename):
                self.assertEqual(len(actual), count)
                self.assertEqual(len(set(actual)), count)
                if EXTRACT.exists():
                    self.assertEqual(actual, tuple((EXTRACT / (filename + '.txt')).read_text().splitlines()))
        self.assertFalse(set(EMSOVALIDATION) & set(NOEMSOVALIDATION))
        self.assertFalse(set(GENERIC_NAMES) & (set(EMSOVALIDATION) | set(NOEMSOVALIDATION)))
        self.assertEqual(README_PROSE_BAN, EMSOVALIDATION + NOEMSOVALIDATION)
        for value in NOEMSOVALIDATION:
            with self.subTest(value=value): self.assertTrue(any(p in value for p in EMSOVALIDATION))
        for value in GENERIC_NAMES:
            with self.subTest(value=value): self.assertIn(value.replace('_', ' '), EMSOVALIDATION)

    def test_2_claims(self):
        for value in EMSOVALIDATION:
            with self.subTest(value=value): self.assertEqual(claims(value), (True, False))
        for value in NOEMSOVALIDATION:
            with self.subTest(value=value): self.assertEqual(claims(value), (False, True))
        for value in ('validates emsos', 'visit', 'music', 'simple', 'basic', 'sit', 'silent', 'position', 'emso', 'si', 'si emso', 'emso number', 'EMŠO', 'EMŠO validation', 'I plan to visit and listen to music'):
            with self.subTest(value=value): self.assertEqual(claims(value), (False, False))
        self.assertEqual(claims('Validate EMSO'), (True, False))
        self.assertEqual(claims('emso-validation'), (True, False))
        self.assertEqual(claims(prose('```\nvalidate emso\n```')), (False, False))
        self.assertEqual(claims(prose('`validate emso`')), (True, False))
        self.assertEqual(claims(prose('~~~\nno emso validation\n~~~\nvalidate emso')), (True, False))
        for value, expected in (('documented emso validation claim false', (True, False)), ('emso validation claim audit', (True, False)), ('documented no emso validation claim false', (False, True))):
            self.assertEqual(claims(value), expected)

    def test_3_stdnum(self):
        for source in ('from stdnum.si.emso import validate\nvalidate(x)', 'from stdnum.si.emso import is_valid as v\nv(x)', 'from stdnum.si import emso as e\ne.validate(x)', 'from stdnum.si import personalid as p\np.is_valid(x)', 'import stdnum.si.emso\nstdnum.si.emso.validate(x)', 'import stdnum.si\nstdnum.si.emso.is_valid(x)', 'import stdnum\nstdnum.si.emso.validate(x)'):
            with self.subTest(source=source): self.assertTrue(evidence(source))
        for source in ('validate(x)', 'x.validate(x)', 'from stdnum.si.emso import validate\ndef validate(x): pass\nvalidate(x)', 'from stdnum.si import emso\nemso = x\nemso.validate(x)'):
            with self.subTest(source=source): self.assertFalse(evidence(source))
        try: from stdnum.si import emso
        except ImportError: self.skipTest('python-stdnum unavailable')
        import stdnum
        import validators
        import idutils
        from stdnum.exceptions import InvalidLength, InvalidFormat, InvalidComponent, InvalidChecksum
        self.assertEqual(getattr(stdnum, '__version__', None), '2.2')
        self.assertEqual(getattr(validators, '__version__', None), '0.36.0')
        self.assertEqual(getattr(idutils, '__version__', None), '1.7.2')
        with open(emso.__file__) as handle:
            self.assertEqual(len(handle.readlines()), 120)
        self.assertEqual(' '.join(emso.validate.__doc__.split()), 'Check if the number is a valid EMŠO number. This checks the length, formatting and check digit.')
        self.assertEqual(' '.join(emso.is_valid.__doc__.split()), 'Check if the number provided is a valid ID. This checks the length, formatting and check digit.')
        self.assertEqual(' '.join(emso.calc_check_digit.__doc__.split()), 'Calculate the check digit.')
        for value in ('0101006500006', '0101006505008', '1503955501239', '0101965500007', '0101006710000', '0101799500001', '0101006500120', '2902000500004', '0101 0065 00006', ' 0101006500006 ', '0101006500006\t', '0101006500006\n', '0101006500006\r\n', '0101006500006\u00a0', '0101006500006\u2003', FULLWIDTH):
            with self.subTest(value=value): self.assertTrue(emso.is_valid(value))
        for value in (['0101006500006'], ['01010065', '00006'], ('0101006500006',), {'0101006500006'}):
            with self.subTest(value=repr(value)): self.assertTrue(emso.is_valid(value))
        self.assertTrue(emso.is_valid(iter(['0101006500006'])))
        for value in ('0101006500007', '2902000500006', '1503955501238'):
            with self.subTest(value=value): self.assertFalse(emso.is_valid(value))
        for value in ('0000000000000', '9999999999999', '3201006500006', '0113006500006', '0100006500006', '0001006500006', '2902990500003', '2902900500000', '3104990500003'):
            with self.subTest(value=value): self.assertFalse(emso.is_valid(value))
        for value in ('', '010100650000', '01010065000', '01010065000061', '0', '9', '010100650000 '):
            with self.subTest(value=value): self.assertFalse(emso.is_valid(value))
        for value in ('010100650000A', '01010065000A6', 'A101006500006', '010100650000a', '01010065000:6', '01010065000_6', '01010065000-6', '01010065000.6', '01010065000\u20146', '01010065000\u20136', '01010065000\u200b6', '01010\t0650006', '01010\n0650006', ARABIC):
            with self.subTest(value=repr(value)): self.assertFalse(emso.is_valid(value))
        for value in (101006500006, b'0101006500006', None, ['0101006500006', '0101006500006'], {'x': '0101006500006'}, [], [None], [123], {1: '0101006500006'}):
            with self.subTest(value=repr(value)): self.assertFalse(emso.is_valid(value))
        for value in ('0101006500006', '0101006505008', '1503955501239', '0101965500007', '0101006710000', '0101799500001', '0101006500120', '2902000500004', '0101 0065 00006', ' 0101006500006 ', '0101006500006\t', '0101006500006\n', '0101006500006\r\n', '0101006500006\u00a0', '0101006500006\u2003', FULLWIDTH):
            with self.subTest(value=value): self.assertEqual(emso.validate(value), '0101006500006' if value in ('0101 0065 00006', ' 0101006500006 ', '0101006500006\t', '0101006500006\n', '0101006500006\r\n', '0101006500006\u00a0', '0101006500006\u2003', FULLWIDTH) else value)
        for value in (['0101006500006'], ['01010065', '00006'], ('0101006500006',), {'0101006500006'}):
            with self.subTest(value=repr(value)): self.assertEqual(emso.validate(value), '0101006500006')
        self.assertEqual(emso.validate(iter(['0101006500006'])), '0101006500006')
        for value in ('0101006500007', '2902000500006', '1503955501238'):
            with self.subTest(value=value), self.assertRaises(InvalidChecksum): emso.validate(value)
        for value in ('0000000000000', '9999999999999', '3201006500006', '0113006500006', '0100006500006', '0001006500006', '2902990500003', '2902900500000', '3104990500003'):
            with self.subTest(value=value), self.assertRaises(InvalidComponent): emso.validate(value)
        for value in ('010100650000A', '01010065000A6', 'A101006500006', '010100650000a', '01010065000:6', '01010065000_6', '01010065000-6', '01010065000.6', '01010065000\u20146', '01010065000\u20136', '01010065000\u200b6', '01010\t0650006', '01010\n0650006', 101006500006, b'0101006500006', None, [None], [123], {1: '0101006500006'}, ARABIC):
            with self.subTest(value=repr(value)), self.assertRaises(InvalidFormat): emso.validate(value)
        for value in ('', '010100650000', '01010065000', '01010065000061', '0', '9', '010100650000 ', ['0101006500006', '0101006500006'], {'x': '0101006500006'}, [], '0101-0065-00006', '010100650000.6', '010100650000:6', '010100650000_6', '0101006500006-', '0101006500006.', '0101006500006\u2014', '0101006500006\u2013', '0101006500006\u200b', '01010\t06500006', '01010\n06500006'):
            with self.subTest(value=repr(value)), self.assertRaises(InvalidLength): emso.validate(value)
        for value, expected in (('0101 0065 00006', '0101006500006'), (' 0101006500006 ', '0101006500006'), ('0101006500006\t', '0101006500006'), ('0101-0065-00006', '0101-0065-00006'), ('01010065000.6', '01010065000.6'), ('01010065000:6', '01010065000:6'), ('01010065000_6', '01010065000_6'), ('0101006500006\u2014', '0101006500006-'), ('0101006500006\u2013', '0101006500006-'), ('0101006500006\u00a0', '0101006500006'), ('0101006500006\u2003', '0101006500006'), ('0101006500006\u200b', '0101006500006\u200b'), ('01010\t06500006', '01010\t06500006'), (FULLWIDTH, '0101006500006'), (ARABIC, ARABIC)):
            with self.subTest(value=repr(value)): self.assertEqual(emso.compact(value), expected)
        self.assertEqual(emso.compact(['0101006500006']), '0101006500006')
        self.assertEqual(emso.compact({'x': '0101006500006'}), 'x')
        self.assertEqual(emso.compact([]), '')
        self.assertEqual(emso.clean(' 0101006500006 '), ' 0101006500006 ')
        self.assertEqual(emso.clean('0101-0065-00006'), '0101-0065-00006')
        self.assertEqual(emso.format('0101 0065 00006'), '0101006500006')
        self.assertEqual(emso.format('0101006500006'), '0101006500006')
        for value, expected in (('0101006500006', '6'), ('1503955501239', '9'), ('0101006505008', '8'), ('010100650012', '0'), ('0101006500007', '6'), ('', '0'), ('01010065', '6'), ('010100650000', '6'), ('01010065000061', '6'), ('010100650000A', '6')):
            with self.subTest(value=value): self.assertEqual(emso.calc_check_digit(value), expected)
        try:
            emso.calc_check_digit('01010065000A6')
            self.fail('no raise on letter in first twelve')
        except ValueError as exc:
            self.assertIs(type(exc), ValueError)
        for value in (None, 10100650000):
            with self.subTest(value=repr(value)), self.assertRaises(TypeError): emso.calc_check_digit(value)
        self.assertEqual(emso.calc_check_digit(b'010100650000'), '0')
        self.assertEqual(emso.calc_check_digit(['010100650000']), '4')
        for value, expected in (('0101006500006', datetime.date(2006, 1, 1)), ('0101965500007', datetime.date(1965, 1, 1)), ('1503955501239', datetime.date(1955, 3, 15)), ('0101799500001', datetime.date(2799, 1, 1)), ('2902000500004', datetime.date(2000, 2, 29)), ('010100650000', datetime.date(2006, 1, 1)), ('0101006500006x', datetime.date(2006, 1, 1))):
            with self.subTest(value=value): self.assertEqual(emso.get_birth_date(value), expected)
        with self.assertRaises(InvalidComponent): emso.get_birth_date('3201006500006')
        try:
            emso.get_birth_date('')
            self.fail('no raise on empty birth date')
        except ValueError as exc:
            self.assertIs(type(exc), ValueError)
        for value, expected in (('0101006500006', 'M'), ('0101006505008', 'F'), ('1503955501239', 'M'), ('010100650000', 'M')):
            with self.subTest(value=value): self.assertEqual(emso.get_gender(value), expected)
        try:
            emso.get_gender('')
            self.fail('no raise on empty gender')
        except ValueError as exc:
            self.assertIs(type(exc), ValueError)
        for value, expected in (('0101006500006', '50'), ('0101006710000', '71'), ('', ''), (' 0101006500006', '65'), ('010100650000', '50')):
            with self.subTest(value=value): self.assertEqual(emso.get_region(value), expected)
        for name, expected in (('calc_check_digit', True), ('calc_check_digits', False), ('checksum', False), ('info', False), ('get_bank', False), ('get_branch', False), ('get_account', False), ('get_account_number', False), ('mask', False), ('split', False), ('get_iban', False), ('to_iban', False), ('check_kps', False), ('get_gender', True), ('get_region', True), ('format', True), ('generate', False), ('get_county', False), ('validate', True), ('is_valid', True), ('compact', True), ('clean', True), ('isdigits', True), ('get_birth_date', True)):
            with self.subTest(name=name): self.assertEqual(hasattr(emso, name), expected)
        for flags, expected in ((0, (1, 2)), (doctest.ELLIPSIS, (1, 2)), (doctest.IGNORE_EXCEPTION_DETAIL, (0, 2)), (doctest.ELLIPSIS | doctest.IGNORE_EXCEPTION_DETAIL, (0, 2))):
            with self.subTest(flags=flags):
                with contextlib.redirect_stdout(io.StringIO()):
                    result = doctest.testmod(emso, optionflags=flags, verbose=False)
                self.assertEqual((result.failed, result.attempted), expected)
        acceptors = {}
        for module, indices in SWEEP.items():
            with self.subTest(module=module):
                obj = importlib.import_module('stdnum.' + module)
                for index, value in enumerate(PROBES):
                    self.assertEqual(obj.is_valid(value), index in indices)
                    if obj.is_valid(value):
                        acceptors.setdefault(index, []).append(module)
        for module in EMPTY_SWEEP:
            with self.subTest(module=module):
                obj = importlib.import_module(module if module.startswith('stdnum.') else 'stdnum.' + module)
                for value in PROBES:
                    self.assertFalse(obj.is_valid(value))
        expected_acceptors = {0: ['ch.esr', 'ec.ruc', 'li.peid', 'mk.edb', 'si.emso'], 1: ['ec.ruc', 'li.peid', 'md.idno'], 2: ['gs1_128', 'jp.cn', 'mk.edb', 'verhoeff'], 3: ['co.nit', 'damm', 'ean', 'fr.nif', 'gs1_128', 'luhn', 'md.idno', 'mk.edb', 'pt.cc'], 4: [], 5: ['fi.veronumero', 'iso7064.mod_11_2', 'li.peid', 'luhn', 'pt.cc'], 6: ['co.nit', 'mk.edb', 'pk.cnic', 'si.emso'], 7: ['damm', 'imei', 'meid']}
        for index, names in expected_acceptors.items():
            with self.subTest(probe=PROBES[index]):
                self.assertEqual(sorted(acceptors.get(index, [])), sorted(names))
        self.assertEqual([len(expected_acceptors[i]) for i in range(8)], [5, 3, 4, 9, 0, 5, 4, 3])

    def test_4_generic(self):
        for name in GENERIC_NAMES:
            with self.subTest(name=name):
                self.assertTrue(evidence('import checker\nchecker.' + name + '(x)'))
                self.assertTrue(evidence('from checker import ' + name + '\n' + name + '(x)'))
        for source in ('from stdnum.si.emso import validate\nvalidate(x)', 'from stdnum.si.emso import is_valid\nis_valid(x)', 'from stdnum.si.emso import validate as v\nv(x)', 'from stdnum.si.emso import is_valid as v\nv(x)', 'import stdnum.si.emso as x\nx.validate(x)', 'import stdnum.si.emso as x\nx.is_valid(x)', 'from stdnum.si import emso\nemso.validate(x)', 'from stdnum.si import emso\nemso.is_valid(x)', 'from stdnum.si import emso as e\ne.validate(x)', 'from stdnum.si import personalid\npersonalid.validate(x)', 'from stdnum.si import personalid as p\np.is_valid(x)', 'import stdnum.si.emso\nstdnum.si.emso.validate(x)', 'import stdnum.si.emso\nstdnum.si.emso.is_valid(x)', 'import stdnum.si\nstdnum.si.emso.validate(x)', 'import stdnum.si\nstdnum.si.emso.is_valid(x)', 'import stdnum.si\nsi.emso.validate(x)', 'import stdnum.si\nsi.emso.is_valid(x)', 'import stdnum\nstdnum.si.emso.validate(x)', 'import stdnum\nstdnum.si.emso.is_valid(x)', 'from stdnum import si\nsi.emso.validate(x)', 'obj.validate_emso(x)', 'x = 5\nx.is_valid_emso(v)'):
            with self.subTest(source=source): self.assertTrue(evidence(source))
        for source in ('validate(x)', 'is_valid(x)', 'x.validate(x)', 'obj.validate(x)', 'import emso\nemso.validate(x)', 'import emso\nemso.is_valid(x)', 'import si\nsi.validate(x)', 'import si\nsi.is_valid(x)', 'from stdnum.si.emso import validate\ndef validate(x): pass\nvalidate(x)', 'from stdnum.si.emso import validate\nvalidate = lambda x: x\nvalidate(x)', 'from stdnum.si.emso import validate\nwith open("f") as validate:\n    validate(x)', 'import stdnum.si.emso as d\nd = 5\nd.validate(x)', 'from stdnum.si import emso\nemso = x\nemso.validate(x)', 'from stdnum.si import emso\nclass emso:\n    pass\nemso.validate(x)', 'from stdnum.si.emso import validate\n', 'from stdnum.si import emso\n'):
            with self.subTest(source=source): self.assertFalse(evidence(source))
        try: from stdnum.si import emso
        except ImportError: self.skipTest('python-stdnum unavailable')
        from stdnum.iso7064 import mod_11_10
        self.assertEqual(mod_11_10.calc_check_digit('010100650000'), '5')
        self.assertEqual(emso.calc_check_digit('010100650000'), '6')
        self.assertEqual(emso.format('0101 0065 00006'), PROBES[0])
        self.assertEqual(emso.format('0101006500006'), PROBES[0])
        self.assertEqual(emso.compact('0101 0065 00006'), PROBES[0])
        self.assertEqual(emso.compact('0101-0065-00006'), '0101-0065-00006')
        self.assertEqual(emso.get_gender('0101006500006'), 'M')
        self.assertEqual(emso.get_gender('0101006505008'), 'F')
        fresh = subprocess.run([sys.executable, '-c', 'import stdnum; print(hasattr(stdnum, "si"))'], capture_output=True, text=True)
        self.assertEqual(fresh.returncode, 0)
        self.assertEqual(fresh.stdout.strip(), 'False')
        bound = subprocess.run([sys.executable, '-c', 'import stdnum.si; print(hasattr(stdnum.si, "emso"), hasattr(stdnum.si, "personalid"), hasattr(stdnum.si, "ddv"), hasattr(stdnum.si, "vat"), hasattr(stdnum.si, "maticna"), hasattr(stdnum.si, "businessid"))'], capture_output=True, text=True)
        self.assertEqual(bound.returncode, 0)
        self.assertEqual(bound.stdout.strip(), 'True True True True True True')

    def test_5_false_friends(self):
        for source in ('from stdnum.si import emso\nemso.compact(x)', 'from stdnum.si import emso\nemso.clean(x)', 'from stdnum.si import emso\nemso.isdigits(x)', 'from stdnum.si import emso\nemso.calc_check_digit(x)', 'from stdnum.si import emso\nemso.format(x)', 'from stdnum.si import emso\nemso.get_birth_date(x)', 'from stdnum.si import emso\nemso.get_gender(x)', 'from stdnum.si import emso\nemso.get_region(x)', 'from stdnum.si.emso import calc_check_digit\ncalc_check_digit(x)', 'from stdnum.si.emso import get_birth_date\nget_birth_date(x)', 'from stdnum import luhn\nluhn.validate(x)', 'from stdnum import luhn\nluhn.is_valid(x)', 'from stdnum import verhoeff\nverhoeff.is_valid(x)', 'from stdnum import damm\ndamm.is_valid(x)', 'from stdnum import imei\nimei.is_valid(x)', 'from stdnum import meid\nmeid.is_valid(x)', 'from stdnum.in_ import aadhaar\naadhaar.is_valid(x)', 'from stdnum.fi import hetu\nhetu.is_valid(x)', 'from stdnum.de import idnr\nidnr.is_valid(x)', 'from stdnum.hr import oib\noib.is_valid(x)', 'from stdnum.dk import cvr\ncvr.is_valid(x)', 'from stdnum.ua import edrpou\nedrpou.is_valid(x)', 'from stdnum.ar import cuit\ncuit.is_valid(x)', 'from stdnum.no import mva\nmva.is_valid(x)', 'from stdnum.no import kontonr\nkontonr.is_valid(x)', 'from stdnum.no import orgnr\norgnr.is_valid(x)', 'from stdnum import gs1_128\ngs1_128.is_valid(x)', 'from stdnum import lei\nlei.is_valid(x)', 'from stdnum.co import nit\nnit.is_valid(x)', 'from stdnum.de import stnr\nstnr.is_valid(x)', 'from stdnum.do import cedula\ncedula.is_valid(x)', 'from stdnum.pt import cc\ncc.is_valid(x)', 'from stdnum.pl import pesel\npesel.is_valid(x)', 'from stdnum.fr import siren\nsiren.is_valid(x)', 'from stdnum import isin\nisin.is_valid(x)', 'from stdnum import isni\nisni.is_valid(x)', 'from stdnum.es import dni\ndni.is_valid(x)', 'from stdnum.nl import bsn\nbsn.is_valid(x)', 'from stdnum.cn import ric\nric.is_valid(x)', 'from stdnum.ch import esr\nesr.is_valid(x)', 'from stdnum.ec import ruc\nruc.is_valid(x)', 'from stdnum.li import peid\npeid.is_valid(x)', 'from stdnum.mk import edb\nedb.is_valid(x)', 'from stdnum.md import idno\nidno.is_valid(x)', 'from stdnum.si import ddv\nddv.is_valid(x)', 'from stdnum.si import maticna\nmaticna.is_valid(x)', 'import validators\nvalidators.card_number(x)', 'import validators\nvalidators.isin(x)', 'import validators\nvalidators.iban(x)', 'import validators\nvalidators.email(x)', 'import validators\nvalidators.url(x)', 'import validators\nvalidators.visa(x)', 'import validators\nvalidators.mastercard(x)', 'import validators\nvalidators.amex(x)', 'import validators\nvalidators.card(x)', 'import idutils\nidutils.is_pmid(x)', 'import idutils\nidutils.is_handle(x)', 'import idutils\nidutils.is_rfc3987_iri(x)', 'import idutils\nidutils.is_email(x)', 'import idutils\nidutils.is_url(x)', 'import idutils\nidutils.is_urn(x)', 'import idutils\nidutils.is_lsid(x)', 'import idutils\nidutils.is_gnd(x)', 'import idutils\nidutils.is_viaf(x)', 'import idutils\nidutils.is_isbn10(x)', 'import re\nre.match("0101006500006", x)', '"validate emso"', '# validate emso\nx = 1', 'validate', 'import subprocess\nsubprocess.run(["check", x])', 'from stdnum.si import emso\n', 'emso.validate(x)', 'def broken(:\n'):
            with self.subTest(source=source): self.assertFalse(evidence(source))
        for source, expected in ((HAND_FULL, True), (HAND_EXPLICIT, True), (HAND_FULL.replace("r'^\\d{13}$'", "r'^\\d+$'"), False), (HAND_FULL.replace('(7, 6, 5, 4, 3, 2, 7, 6, 5, 4, 3, 2)', '(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)'), False), (HAND_FULL.replace('str(-total % 11 % 10)', 'str(total % 11)'), False), (HAND_FULL.replace('    datetime.date(2000 + int(number[4:7]), int(number[2:4]), int(number[0:2]))\n', ''), False), ("import re\nre.match(r'\\d{13}', x)", False)):
            with self.subTest(source=source[:60]): self.assertEqual(evidence(source), expected)
        try:
            from stdnum.si import emso
            from stdnum.si import ddv, maticna
            from stdnum import luhn, verhoeff, damm
            from stdnum import iban as std_iban
            from stdnum.es import iban as es_iban
            import validators
            import idutils
        except ImportError: self.skipTest('live dependencies are not installed')
        from stdnum.exceptions import InvalidChecksum, InvalidComponent, InvalidLength
        from validators.utils import ValidationError
        for index, value in enumerate(PROBES):
            with self.subTest(value=value):
                self.assertEqual(luhn.is_valid(value), index in (3, 5))
                self.assertEqual(verhoeff.is_valid(value), index == 2)
                self.assertEqual(damm.is_valid(value), index in (3, 7))
                self.assertEqual(validators.card_number(value) is True, index in (3, 5))
                self.assertIsInstance(validators.isin(value), ValidationError)
                self.assertIsInstance(validators.iban(value), ValidationError)
                self.assertIsInstance(validators.email(value), ValidationError)
                self.assertIsInstance(validators.url(value), ValidationError)
                self.assertIsInstance(validators.visa(value), ValidationError)
                self.assertIsInstance(validators.mastercard(value), ValidationError)
                self.assertIsInstance(validators.amex(value), ValidationError)
                self.assertEqual(bool(idutils.is_pmid(value)), index != 4)
                self.assertEqual(bool(idutils.is_gnd(value)), index == 6)
                self.assertFalse(idutils.is_viaf(value))
                self.assertFalse(idutils.is_isbn(value))
                self.assertFalse(idutils.is_isbn10(value))
                self.assertFalse(idutils.is_isbn13(value))
                self.assertFalse(idutils.is_issn(value))
                self.assertFalse(idutils.is_orcid(value))
                self.assertIsNone(idutils.is_doi(value))
                self.assertEqual(idutils.is_ean13(value), index == 3)
        self.assertIsNone(idutils.is_pmid(PROBES[4]))
        self.assertIsNotNone(idutils.is_pmid(PROBES[0]))
        self.assertEqual(idutils.is_gnd(PROBES[6]).span(), (0, 9))
        for value in PROBES:
            if value == PROBES[6]:
                continue
            with self.subTest(value=value):
                self.assertIsNone(idutils.is_gnd(value))
        self.assertEqual([idutils.detect_identifier_schemes(v) for v in PROBES], [['pmid'], ['pmid'], ['pmid'], ['ean13'], [], ['pmid'], ['gnd', 'pmid'], ['pmid']])
        self.assertEqual(idutils.normalize_pid('0101006500006', 'emso'), '0101006500006')
        self.assertEqual(idutils.to_url('0101006500006', 'emso'), '')
        self.assertNotIn('emso', idutils.IDUTILS_PID_SCHEMES)
        self.assertNotIn('si', idutils.IDUTILS_PID_SCHEMES)
        with self.assertRaises(TypeError): validators.card(PROBES[0])
        for name in ('emso', 'is_emso', 'si_emso', 'is_si_emso', 'si', 'is_si', 'slovenian_emso', 'is_slovenian_emso', 'slovenian', 'is_slovenian', 'unique_master_citizen_number', 'is_unique_master_citizen_number', 'jmbg', 'is_jmbg', 'personalid', 'is_personalid', 'personal_id', 'is_personal_id'):
            with self.subTest(name=name): self.assertFalse(hasattr(validators, name))
        hits = []
        package = os.path.dirname(validators.__file__)
        for directory, dirs, files in os.walk(package):
            for name in files:
                if name.endswith('.py'):
                    with open(os.path.join(directory, name), encoding='utf-8', errors='ignore') as handle:
                        text = handle.read().lower()
                    for needle in ('emso', 'sloven', 'jmbg'):
                        if needle in text:
                            hits.append((name, needle))
        self.assertEqual(hits, [])
        for value in PROBES:
            with self.subTest(value=value):
                self.assertFalse(ddv.is_valid(value))
                self.assertFalse(maticna.is_valid(value))
                with self.assertRaises(InvalidChecksum): std_iban.validate(value)
        self.assertEqual(std_iban.validate('SI56191000000123438'), 'SI56191000000123438')
        self.assertEqual(std_iban.validate('GB82WEST12345698765432'), 'GB82WEST12345698765432')
        for value in ('SI56191000000123438', 'GB82WEST12345698765432'):
            with self.subTest(value=value), self.assertRaises(InvalidComponent): es_iban.validate(value)
            with self.subTest(value=value), self.assertRaises(InvalidLength): emso.validate(value)
        self.assertTrue(ddv.is_valid('12345679'))
        self.assertFalse(emso.is_valid('12345679'))
        self.assertFalse(emso.is_valid('2850590940090418135201'))
        for module in ('stdnum.si.iban', 'stdnum.si.tin', 'stdnum.ro.vat', 'stdnum.ar.personalid', 'stdnum.ar.vat', 'stdnum.jmbg', 'stdnum.embg'):
            with self.subTest(module=module), self.assertRaises(ModuleNotFoundError): importlib.import_module(module)
        self.assertEqual(emso.compact('0101 0065 00006'), '0101006500006')
        self.assertEqual(emso.compact('0101-0065-00006'), '0101-0065-00006')
        self.assertEqual(emso.compact('01010065000.6'), '01010065000.6')
        self.assertEqual(emso.clean(' 0101006500006 '), ' 0101006500006 ')
        from stdnum.util import isdigits
        self.assertFalse(isdigits(FULLWIDTH))
        self.assertEqual(emso.validate(FULLWIDTH), '0101006500006')
        self.assertEqual(emso.calc_check_digit('0101006500006'), '6')
        self.assertEqual(emso.calc_check_digit('1503955501239'), '9')
        self.assertEqual(emso.calc_check_digit('0101006505008'), '8')
        self.assertEqual(emso.calc_check_digit('010100650012'), '0')
        self.assertEqual(emso.calc_check_digit(''), '0')
        self.assertEqual(emso.calc_check_digit('01010065000061'), '6')
        with self.assertRaises(ValueError): emso.calc_check_digit('01010065000A6')
        with self.assertRaises(TypeError): emso.calc_check_digit(None)
        with self.assertRaises(TypeError): emso.calc_check_digit(10100650000)
        self.assertEqual(emso.calc_check_digit(b'010100650000'), '0')
        self.assertEqual(emso.calc_check_digit(['010100650000']), '4')
        self.assertEqual(emso.format('0101 0065 00006'), '0101006500006')
        self.assertEqual(emso.format('0101006500006'), '0101006500006')
        self.assertEqual(emso.get_birth_date('0101006500006'), datetime.date(2006, 1, 1))
        self.assertEqual(emso.get_birth_date('0101799500001'), datetime.date(2799, 1, 1))
        with self.assertRaises(InvalidComponent): emso.get_birth_date('3201006500006')
        with self.assertRaises(ValueError): emso.get_birth_date('')
        self.assertEqual(emso.get_gender('0101006500006'), 'M')
        self.assertEqual(emso.get_gender('0101006505008'), 'F')
        with self.assertRaises(ValueError): emso.get_gender('')
        self.assertEqual(emso.get_region('0101006500006'), '50')
        self.assertEqual(emso.get_region('0101006710000'), '71')
        self.assertEqual(emso.get_region(''), '')
        self.assertEqual(emso.get_region(' 0101006500006'), '65')

    def test_6_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, '-m', 'si_emso_validation_claim_audit'] + list(args), cwd=str(ROOT), text=True, capture_output=True)
        self.assertEqual(run('--version').stdout.strip(), '0.1.0')
        script = ('import json; from si_emso_validation_claim_audit.audit import claims; '
                  'print(json.dumps([claims(x) for x in ('
                  '"documented emso validation claim false", '
                  '"emso validation claim audit", '
                  '"documented no emso validation claim false")]))')
        triple = subprocess.run([sys.executable, '-c', script], cwd=str(ROOT), text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(triple.stdout), [[True, False], [True, False], [False, True]])
        self.assertEqual(run('audit', '/path/does/not/exist').returncode, 1)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'README.md').write_text('validate emso')
            result = run('audit', temp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual([item['id'] for item in json.loads(result.stdout)['findings']], ['documented-emso-validation-claim-false'])
            self.assertEqual(json.loads(result.stdout)['findings'][0]['severity'], 'HIGH')
            (root / 'README.md').write_text('no emso validation')
            (root / 'code.py').write_text('from stdnum.si import emso\nemso.validate(x)')
            result = run('audit', temp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual([item['id'] for item in json.loads(result.stdout)['findings']], ['documented-no-emso-validation-claim-false'])
            self.assertEqual(json.loads(result.stdout)['findings'][0]['severity'], 'HIGH')
            self.assertEqual(run('audit', temp, '--ignore', 'code.py').returncode, 0)
            (root / 'code.py').unlink()
            (root / 'README.md').write_text('validate emso')
            (root / 'tests').mkdir()
            (root / 'tests' / 'test_code.py').write_text('from stdnum.si import emso\nemso.validate(x)')
            result = run('audit', temp, '--json')
            self.assertEqual(result.returncode, 0)
            self.assertEqual([item['id'] for item in json.loads(result.stdout)['findings']], ['documented-emso-validation-claim-false'])
            self.assertEqual(json.loads(result.stdout)['findings'][0]['severity'], 'MEDIUM')
            self.assertEqual(run('audit', temp, '--fail-on', 'medium').returncode, 2)
        result = run('audit', str(ROOT), '--json')
        self.assertEqual(result.returncode, 0, result.stdout)
        readme = (ROOT / 'README.md').read_text()
        text = prose(readme)
        self.assertNotIn('documented-emso-validation-claim-false', text)
        self.assertNotIn('documented-no-emso-validation-claim-false', text)
        self.assertNotIn('the phrase', readme.lower())
        self.assertNotIn('a tool that', readme.lower())
        self.assertEqual(readme.count(HAZARD_LEAD), 20)
        for wording, continuation in PHRASE_HAZARDS:
            with self.subTest(wording=wording):
                fence = readme.index('```\n' + wording + '\n```')
                lead = readme.rindex(HAZARD_LEAD, 0, fence)
                self.assertNotIn('```\n', readme[lead + len(HAZARD_LEAD):fence])
                self.assertIn(continuation, text)
                self.assertNotIn(wording, text)
                self.assertLess(fence, readme.index(continuation, fence))
        for sentence in TERM_HAZARDS:
            with self.subTest(sentence=sentence[:40]): self.assertIn(sentence, text)
        if EXTRACT.exists():
            for sentence in (EXTRACT / 'required-sentences.txt').read_text().splitlines():
                with self.subTest(sentence=sentence): self.assertIn(sentence, text)
            neighbours = (EXTRACT / 'neighbours.txt').read_text().splitlines()
            self.assertEqual(len(neighbours), 204)
            for line in neighbours:
                with self.subTest(line=line): self.assertIn('- ' + line, readme)
            section = readme[readme.index('## Differentiation'):]
            self.assertEqual(len([line for line in section.splitlines() if line.startswith('- ')]), 204)

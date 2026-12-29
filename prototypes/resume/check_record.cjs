// Imported rows must have the extension's record shape and work with its student answers.
// Expected values were written before the parser produced schoolCountry or graduationTerm.
'use strict';
const assert = require('node:assert/strict');
require('../../extension/policy.js');
require('../../extension/student.js');
const R = require('./parser.js');

// One-column page: each entry is [left text, right text, bold].
const page = lines => {
  const items = [];
  const add = (str, x, y, size, font) => items.push({str, transform: [size, 0, 0, size, x, y], width: str.length * size * 0.5, height: size, fontName: font});
  lines.forEach(([left, right, bold], i) => {
    const y = 740 - i * 18, size = bold ? 12 : 10, font = bold ? 'b' : 'r';
    add(left, 50, y, size, font);
    if (right) add(right, 560 - right.length * size * 0.5, y, size, font);
  });
  return [{width: 612, height: 792, items}];
};
const rows = (...entry) => R.toProfile(R.parse(page([['Jordan Sample', '', true], ['EDUCATION', '', true], ...entry]))).education;
const one = (...entry) => {
  const found = rows(...entry);
  assert.equal(found.length, 1, JSON.stringify(found));
  return found[0];
};

const current = one(['Example State University', 'Austin, TX', true], ['Bachelor of Science in Computer Science', 'Aug 2024 – May 2028']);
assert.deepEqual(Object.keys(current), 'school schoolCountry degree major startDate endDate graduationTerm gpa gpaScale'.split(' '));
assert.equal(current.schoolCountry, 'United States');
assert.equal(current.graduationTerm, '');
assert.equal(current.endDate, '2028-05');

const term = one(['Example State University', 'Columbus, Ohio', true], ['Bachelor of Arts in History', 'Expected Spring 2028']);
assert.equal(term.schoolCountry, 'United States');
assert.equal(term.graduationTerm, 'Spring 2028');
assert.equal(term.endDate, '');

assert.equal(one(['Example University', 'Toronto, ON', true], ['Bachelor of Science in Biology', 'Sep 2024 – Apr 2028']).schoolCountry, 'Canada');
assert.equal(one(['Example University', 'London, England', true], ['Master of Science in Economics', 'Sep 2025 – Sep 2026']).schoolCountry, 'United Kingdom');
// A state in the school's name is not a stated location.
assert.equal(one(['University of Texas at Austin', '', true], ['Bachelor of Science in Physics', 'Class of 2027']).schoolCountry, '');
assert.equal(one(['University of Texas at Austin', '', true], ['Bachelor of Science in Physics', 'Class of 2027']).graduationTerm, '');
// Two degree abbreviations are not a place.
assert.equal(one(['Example University', '', true], ['BS, MS in Mathematics', 'Aug 2023 – May 2028']).schoolCountry, '');

const job = R.toProfile(R.parse(page([['EXPERIENCE', '', true], ['Sample Labs', 'Austin, TX', true], ['Software Engineering Intern', 'Jun 2026 – Aug 2026']]))).experience;
assert.deepEqual(Object.keys(job[0]), 'company jobTitle location startDate endDate current description'.split(' '));
assert.equal(job[0].current, false);
assert.equal(job[0].description, '');

// The imported rows drive Codex's enrollment deduction.
const education = rows(['Example State University', 'Austin, TX', true], ['Bachelor of Science in Computer Science', 'Aug 2024 – May 2028'],
  ['Sample Community College', 'Austin, TX', true], ['Associate of Science', 'Aug 2022 – May 2024']);
const enrolled = globalThis.FWStudent.enrollment({education}, new Date('2027-02-21T00:00:00Z'));
assert.equal(enrolled?.active, true);
assert.equal(enrolled.degree, 'bachelor');
assert.equal(enrolled.country, 'united states');

console.log('record shape: all checks passed');

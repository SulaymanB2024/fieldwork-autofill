# Test résumé format and answer conventions

Every case is two files in `cases/dev/` or `cases/heldout/`: `NN-slug.html` (the résumé, self-contained,
no network resources) and `NN-slug.json` (the expected answers, written before any parser output is seen).
The runner prints the HTML to a US Letter PDF with headless Chromium and reads it back with PDF.js.

All people, employers and details are invented. Use `.example` e-mail addresses and 555-01xx phone numbers.
Real university names are fine.

```json
{
  "note": "one line: what makes this layout hard",
  "education": [
    {"school": "", "degree": "", "major": "", "startDate": "", "endDate": "", "gpa": "", "gpaScale": ""}
  ],
  "experience": [
    {"company": "", "jobTitle": "", "location": "", "startDate": "", "endDate": "", "current": false}
  ]
}
```

An empty string means the résumé does not state it, or it cannot be written in the field without guessing.

- **Dates** are `YYYY-MM`, the format of the extension's month inputs. A year alone (`2024`) or a season
  (`Summer 2025`) gives no month, so the answer is `""`. A single graduation date (`May 2027`,
  `Expected May 2027`) is the education `endDate`. `Class of 2027` is `""`.
- **Current roles** (`Present`, `Current`, `Now`) have `"current": true` and `"endDate": ""`.
- **school** is the institution's name only, without its city. A sub-college or honors program named
  alongside it (`McCombs School of Business`) is not part of the answer: give the university.
- **degree** is the degree as written, without the field: `Bachelor of Science in Computer Science` gives
  degree `Bachelor of Science`, major `Computer Science`; `B.S. Computer Science` gives `B.S.` and
  `Computer Science`; `Bachelor of Business Administration, Finance` gives `Bachelor of Business
  Administration` and `Finance`. A high school diploma line with no degree words has degree `""`.
- **major** excludes minors, concentrations and certificates. A double major is kept as written.
- **gpa** is the cumulative GPA as written; **gpaScale** only when written (`3.85/4.00` gives `3.85`, `4.00`).
  Never the major GPA when a cumulative one is shown; if only a major GPA is shown, `""`.
- **experience** is paid or formal work: jobs, internships and research positions, under headings about
  work, experience, employment, internships or research. Leadership, clubs, activities, volunteering and
  projects are NOT work history, even when they list a role and dates.
- **company** and **jobTitle** are as written. Two roles at one employer are two records with the same company.
- **location** is as written (`Austin, TX`, `Remote`), `""` if the entry states none.

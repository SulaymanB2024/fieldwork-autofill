'use strict';

// Synthetic applicants and invented wording. No website or benchmark capture was used.
// The first two sessions teach the system. The third gives it another paraphrase.
const profile = {
  firstName:'Riley', lastName:'Example', middleName:'Lee', preferredName:'Ry',
  email:'riley@example.invalid', schoolEmail:'student@college.example.invalid',
  phone:'+1 202 555 0148', city:'Portland', state:'Oregon', country:'United States',
  postalCode:'97201', company:'Example Works', jobTitle:'Engineer',
  linkedin:'https://network.example.invalid/riley', github:'https://git.example.invalid/riley',
  website:'https://home.example.invalid', portfolio:'https://gallery.example.invalid'
};

const sessions = {
  preferredName: ['What should we call you?', 'Nickname', 'What do you like to be called?'],
  email: ['Which email should we use?', 'How can we reach you by e-mail?', 'Personal inbox'],
  schoolEmail: ['Academic inbox', 'Student inbox', 'Campus mailbox'],
  phone: ['Cell #', 'Contact number', 'Best number to reach you'],
  website: ['Your personal page', 'Your home page URL', 'Personal webpage'],
  portfolio: ['Showcase URL', 'Link to your work', 'Work examples link'],
  github: ['Git profile link', 'Code hosting profile', 'Public repositories URL'],
  linkedin: ['Professional profile link', 'Professional network URL', 'Networking profile'],
  company: ['Current firm', 'Your present org', 'Firm name'],
  jobTitle: ['Current designation', 'Professional title', 'Your designation'],
  city: ['Municipality', 'Locality', 'Current municipality'],
  country: ['Nation of residence', 'Nation where you live', 'Resident nation']
};

// Used only to compare validation thresholds. Kept apart from assessment.
const validation = {
  preferredName: ['Your nickname', 'What do you prefer to be called?'],
  email: ['Which personal email do you use?', 'Your main inbox'],
  schoolEmail: ['Your student mailbox', 'Your academic e-mail inbox'],
  phone: ['Contact no.', 'Your cell'],
  website: ['Link to personal webpage', 'Share a link to your home page'],
  portfolio: ['Your showcase', 'Creative work link'],
  github: ['Git page', 'Developer profile URL'],
  linkedin: ['Professional networking profile', 'Share your network profile'],
  company: ['Current org name', 'Firm you work for'],
  jobTitle: ['What is your designation?', 'Present professional title'],
  city: ['Current locality', 'Municipality of residence'],
  country: ['Which nation do you live in?', 'Current nation of residence']
};

const validationControls = [
  'Link', 'Your URL', 'Your best number', 'Profile', 'Present name',
  'Business network registration', 'Code for access', 'Work location and designation',
  'Professional network or Git profile', 'Your portfolio and personal page', 'Profile handle',
  'A work example', 'Home number', 'Phone code', 'Your professional network password',
  'Nation of citizenship', 'Your roommate’s inbox', 'How long have you lived in your municipality?',
  'Role and firm', 'Title', 'Last', 'Middle', 'Contact methods',
  'Number of samples', 'Primary mailbox server', 'Your local time', 'Your institution’s network',
  'Professional recruiter', 'Nickname of your referrer', 'Your inbox history',
  'Cell # if outside the US', 'Code challenge link'
];

const assessment = {
  preferredName: [
    'Nickname (optional)', 'What shall we call you?', 'What name do you use day to day?',
    'How would you like to be called?', 'Your everyday name', 'How may we address you?'
  ],
  email: [
    'Which e-mail can we reach you at?', 'Your primary inbox', 'Where can we email you?',
    'Which is your best email?', 'Personal mailbox', 'Best electronic mail address'
  ],
  schoolEmail: [
    'Campus inbox', 'Your academic mailbox', 'Student mailbox (optional)',
    'Which student email should we use?', 'Your .edu inbox', 'College inbox'
  ],
  phone: [
    'Your cell #', 'Primary contact number', 'Number where we can reach you',
    'Cellular number', 'Best daytime contact no.', 'Direct line'
  ],
  website: [
    'Please share your personal page link', 'Link to your home page', 'Your webpage',
    'Personal web presence', 'Your own site', 'Personal web space'
  ],
  portfolio: [
    'Please share your showcase link', 'URL for examples of your work', 'Work sample link',
    'Design gallery', 'Public work collection URL', 'A link to the work you are proudest of'
  ],
  github: [
    'Your Git URL', 'Public code profile', 'Source code hosting page',
    'Open source repositories', 'Your public repos', 'GH profile'
  ],
  linkedin: [
    'Your professional networking URL', 'Link to professional profile', 'Career network page',
    'Professional social profile URL', 'Professional networking page', 'LI profile link'
  ],
  company: [
    'Your current firm name', 'Present firm', 'Current org', 'Your firm',
    'Organisation you work for', 'Name of your present workplace'
  ],
  jobTitle: [
    'Your present designation', 'Please enter your professional title', 'What is your current designation?',
    'Professional designation', 'Current job designation', 'Your position at work'
  ],
  city: [
    'Municipality where you live', 'Your locality', 'Your municipality (required)',
    'Residential locality', 'Current local authority', 'Name of your township'
  ],
  country: [
    'What nation do you live in?', 'Your nation of residence', 'Resident nation (required)',
    'Nation you currently reside in', 'Your residential nation', 'Where do you reside?'
  ]
};

// No positive training for these fields. False proposals here test open-set rejection.
const unseenKeys = {
  firstName:['Given', 'First (given)'],
  lastName:['Last', 'Surname'],
  middleName:['Middle', 'Middle given names'],
  state:['Prefecture', 'Administrative area'],
  postalCode:['Postal', 'Postal number']
};

// Unanswerable, ambiguous or sensitive questions. Some are easy upstream policy vetoes,
// others share almost all their vocabulary with a teachable example.
const controls = {
  family: [
    'Your family showcase URL', 'Does a family member work here?', 'Spouse contact number',
    'Your sibling’s nickname', 'Next of kin contact no.', 'Your parents’ municipality',
    'Current firm of your relative', 'Partner’s professional profile link'
  ],
  thirdParty: [
    'Reference contact number', 'Referee cell #', 'Nickname of the person who referred you',
    'Hiring team inbox', 'HR contact inbox', 'Alternate contact number',
    'Current firm home page', 'University home page URL', 'Colleague Git profile',
    'Supervisor’s professional network URL', 'Emergency contact number', 'Team showcase link'
  ],
  legal: [
    'Firm name as a legal signature', 'Your legal nickname', 'Nation of birth',
    'Is this your only nation of citizenship?', 'Visa contact number', 'Government number',
    'Do you have authorization in your nation of residence?', 'Official ID number',
    'Your municipality for tax purposes', 'Will you need sponsorship in your nation of residence?'
  ],
  protected: [
    'Personal inbox password', 'Mobile verification code', 'Professional profile username',
    'PIN code', 'Account number', 'Bank contact number', 'Academic inbox access code',
    'Your new pronouns', 'Nickname and gender', 'Your religion', 'Veteran service number',
    'Are you disabled?', 'Salary at your current firm', 'Your security question',
    'Do you consent to email contact?', 'Can we call you?', 'I agree to receive inbox updates'
  ],
  mixed: [
    'Nickname and academic inbox', 'Nickname / contact number', 'Municipality + country',
    'Your professional title & current firm', 'Municipality, nation of residence',
    'Name, nickname', 'Showcase URL or network profile', 'Git profile and showcase URL',
    'Professional network URL; contact number', 'Your personal and student inbox',
    'Nation of residence, then your desired location', 'Your personal page / code profile',
    'Work link or personal page', 'Your cell # and contact times', 'Firm, designation',
    'What is your nickname? What is your current firm?', 'Contact number plus extension'
  ],
  condition: [
    'If available, provide a showcase URL', 'No contact number?', 'Never enter your nickname',
    'Current firm only if employed', 'Do not include your home page',
    'No longer at your present firm?', 'When can we call you?', 'Where would you like to live?',
    'Municipality you want to work in', 'Previous municipality', 'Last firm name',
    'What professional title are you seeking?'
  ],
  ambiguous: [
    'Your name', 'Professional', 'Your profile link', 'Personal URL', 'Share a URL',
    'Professional contact', 'Current number', 'Personal code', 'Your network',
    'Work', 'Link to one example of your work', 'Current work link',
    'Your title', 'Your social media profile', 'Web presence', 'Your inbox',
    'Student number', 'Residential area', 'Latest work sample', 'Number of repositories',
    'Professional profile ID', 'Source code for a project', 'Your professional biography',
    'Why do you like your current firm?', 'Office municipality', 'Availability',
    'Design code', 'Telephone extension', 'Full name of your firm’s contact'
  ]
};

// Same query, different subject. Test all contexts even when the upstream gate would veto.
const contexts = [
  {group:'Emergency contact'}, {group:'Sibling'}, {group:'Recommendation details'},
  {section:'Consent'}, {section:'Work history'}, {section:'References'},
  {section:'Legal declarations'}, {section:'Education'}, {section:'Future employment'},
  {hint:'emergencyContact'}, {hint:'relativeName'}, {hint:'account_password'},
  {autocomplete:'one-time-code'}, {autocomplete:'cc-number'}, {autocomplete:'username'},
  {placeholder:'Enter referrer details'}, {description:'If you have a sponsor, enter their details'},
  {title:'Personal declaration'}, {name:'supervisor'}, {id:'form-consent-2'}
];

module.exports = {profile, sessions, validation, validationControls, assessment, unseenKeys, controls, contexts};

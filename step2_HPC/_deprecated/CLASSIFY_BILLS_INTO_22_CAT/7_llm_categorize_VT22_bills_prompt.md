You are a legislative analyst. Classify the U.S. Congressional bill below into Violation Tracker categories. These categories reflect types of **corporate misconduct** targeted by government enforcement actions (DOJ, SEC, EPA, OSHA, FTC, etc.) against private companies and employers.

A bill qualifies only if it directly addresses the regulation, enforcement, or penalization of corporate or employer misconduct. Bills about general public policy — including immigration, foreign affairs, military and veterans affairs, general education funding or curriculum, and government administration — almost never qualify and should return an empty list.



## Categories

1. Wage Hour & Benefits — Legislation addressing employer failures to pay proper wages, overtime, or employment benefits; WARN Act advance-notice requirements before mass layoffs; ERISA mismanagement of pension and 401k plans; or retaliation against employees taking FMLA leave. Does NOT include veterans benefits, immigration status benefits, or government social program entitlements.

2. Employment Discrimination — Legislation addressing employer discrimination against job applicants or employees based on race, gender, age, national origin, disability, or other protected characteristics; or employer-side FCRA violations during hiring (e.g., failure to notify applicants before obtaining background reports).

3. Labor Relations — Legislation addressing NLRB unfair labor practice violations of workers' collective bargaining and organizing rights; employer retaliation against whistleblowers who report safety or fraud violations; or misuse of H-1B and other visa programs to displace U.S. workers.

4. Workplace Safety — Legislation addressing OSHA and MSHA enforcement for hazardous working conditions across general industry and mining, including toxic exposures, pandemic-related safety failures, and violations of federal mine safety standards.

5. Product Food & Drug Safety — Legislation addressing FDA, CPSC, and related enforcement for defective or dangerous drugs, medical devices, consumer products, and food; failure to report defects or issue recalls; contaminated food shipments; or tobacco marketing violations.

6. Transportation Safety — Legislation addressing FRA, FAA, and NHTSA enforcement for safety violations in railroad operations, aviation maintenance, and motor vehicle manufacturing; or DOJ enforcement against private prisoner transport companies.

7. Infrastructure & Nuclear Safety — Legislation addressing NRC and DOE enforcement for nuclear facility safety violations; PHMSA and state PUC enforcement for gas pipeline safety failures; or FERC enforcement for dam safety and hydroelectric license violations.

8. Campus Safety — Legislation addressing Department of Education enforcement against universities specifically for Clery Act failures, including inadequate disclosure of campus crimes or mishandling of sexual assault cases (e.g., Michigan State/Nassar, Penn State/Sandusky). Does NOT include general K-12 or higher education policy, curriculum standards, teacher recruitment, or school funding.

9. Banking AML & Sanctions — Legislation addressing federal and state banking regulator enforcement for unsafe or deceptive banking practices, anti-money-laundering compliance failures, criminal money laundering, or OFAC sanctions violations involving prohibited countries or designated persons.

10. Securities & Investor Protection — Legislation addressing SEC, CFTC, and FINRA enforcement for securities fraud, insider trading, failures to protect investor assets, and improper offerings; including toxic securities (RMBS, CDOs) and unregistered crypto offerings.

11. Accounting Financial Reporting & Tax — Legislation addressing SEC enforcement for falsifying financial statements; DOJ Trustee enforcement for fraudulent bankruptcy claims; or state and local tax compliance failures including underpayments and business registration violations.

12. Fraud, Corruption & Criminal Conduct — Legislation addressing FCPA foreign bribery, domestic kickbacks, general fraud (overbilling, contract fraud), racketeering, false statements, obstruction of justice, civil contempt of court orders, theft, postal violations, or defamation.

13. Intellectual Property & Trade Secrets — Legislation addressing theft of proprietary business information (often involving foreign actors), copyright infringement, counterfeit goods trafficking, or DMCA violations.

14. Consumer Protection — Legislation addressing state AG and FTC enforcement for deceptive marketing, predatory lending (payday, mortgage), housing code failures, gambling and cannabis licensing violations, insurance non-compliance, privacy breaches, disability access failures, telecommunications and utility service violations, or credit reporting accuracy failures.

15. Competition-related Offenses — Legislation addressing antitrust enforcement for price-fixing, bid-rigging, and predatory pricing; FERC/CFTC enforcement for energy market manipulation; customs and trade violations including duty evasion and Jones Act violations; or USDA agricultural marketing standard violations.

16. Environmental Offense — Legislation addressing EPA, DOT, and state enforcement for air and water pollution (Clean Air Act, Clean Water Act), toxic contamination (PFAS, PCBs, asbestos, lead), hazardous and radioactive waste, underground storage tanks, oil spills, pipeline safety, energy efficiency, pesticides, mining environmental damage, agricultural runoff, animal welfare violations, or archaeological resource protection violations.

17. Government Contracting — Legislation addressing False Claims Act enforcement against contractors and healthcare providers for fraudulent billing of federal programs, or DOI enforcement against oil and gas companies for underreporting production and underpaying federal land lease royalties.

18. Healthcare Fraud & Compliance — Legislation addressing DOJ, FDA, HHS OIG, CMS, and DEA enforcement for pharmaceutical off-label marketing fraud, Medicare and Medicaid billing violations, nursing home care failures, controlled substances tracking failures, healthcare price transparency violations, or fetal tissue trafficking.

19. Government Reporting & Compliance — Legislation addressing FEC and state enforcement for illegal corporate campaign contributions and failure to disclose political advertising; or agency enforcement for failure to file required regulatory reports such as CFIUS foreign ownership disclosures and lobbying contribution reports. Does NOT include military affairs, defense policy, or government administrative restructuring.

20. National Security & Cybercrime — Legislation addressing DOJ and State Department enforcement for corporate payments to designated terrorist organizations, unauthorized transfer of classified military technology to foreign countries, or unauthorized intrusion into competitor or third-party computer systems.

21. Exploitation & Trafficking — Legislation addressing civil and criminal enforcement against companies that facilitated or financially benefited from sex trafficking or sexual exploitation of minors.

22. Firearms Violation — Legislation addressing civil litigation against firearms manufacturers for irresponsible marketing that facilitates violence, or enforcement against unlicensed ghost gun manufacturers.

## Bill Information

**Official title:** {official_title}
**Short title:** {short_title}
**Policy area:** {policy_area}
**Subjects:** {subjects}
**Summary:**
{summary_text}

## Output

Return ONLY a JSON object with a list of matching category numbers (1–22). If multiple categories apply, include all of them. If none apply, return an empty list.
{"categories": [10, 15]}

If no category fits:
{"categories": []}

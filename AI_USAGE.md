# AI tool use declaration

- **Tool:** ChatGPT (OpenAI).
- **Used for:** interpreting the assessment brief, discussing algorithm choices, drafting the Python implementation, generating test cases, reviewing the implementation, and preparing documentation.
- **Verification performed during AI-assisted development:** the implementation was run against the supplied example and the exact Part 1–3 CSV results were compared with the supplied reference outputs. Four automated tests pass, including cycle/blocked propagation, duplicate handling, and full-schedule invariants on the supplied dataset. The full 700-distinct-task dataset was run and all four output files were generated.
- **One issue caught:** an initial AI summary miscounted the bay types. The supplied `bays.csv` was checked and the inventory corrected to 7 charger bays, 3 workshop bays, and 3 washbay bays (13 total). The benchmark generator uses the same count.
- **Applicant responsibility:** this is an AI-assisted implementation draft. Before submission, I must personally read the source, re-run the tests and command, verify the outputs, understand the algorithms and limitations, and be able to make a code change without AI assistance. I will not claim to have independently authored or understood code until I have done that work.

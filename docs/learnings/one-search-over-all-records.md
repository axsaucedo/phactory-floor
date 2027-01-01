# One search over the records of all projects

5 commits of 28 December 2026 on a branch of their own, which isn't public. `ph records WORDS` searched what all projects have researched, decided and learned. It is not in the program.

- **What it read:** the Markdown pages in `.github/adrs`, `adrs` and `docs/adrs` of each project beside this one, also in their worktrees, and the phantom's knowledge base. It read them anew at each search and kept no list, so a new project was in it at once. A page that a branch or a copied project has too came once.
- **How it ranked:** by BM25, the usual measure of a search, over words without their endings. A rare word counted more, and so did a word in the title, the path or a heading. Learnings and decisions came a little before research. It showed 8 pages, each with its day and the sentence that fitted best.
- **Speed:** 0.9 to 1.1 seconds over 1150 pages, by the message of its commit.
- **Found:** with the terms of a task, 17 of 20 questions had their page among the first 5. A fresh session with 10 new questions opened the right page first for 8, one of them after a fourth search (on an earlier version).
- **Missed:** of 10 questions in everyday words, only 4 had their page among the first 5. It looked for words and not for their sense. The report of its author, which is in no commit, names 2 kinds that missed: a decision, its trial and its summary say nearly the same, or no word of the question stands on the page. `checks/records.py` plays made-up projects only, so it says nothing about how well real questions are answered.
- **Why it stopped:** a comparison on 29 December found that `grep` and the search each found the right page for 20 of 20 questions. Those numbers are from the trial's notes, which are in no commit. The comparison itself warns that its questions may have been too easy to show a difference, and that `grep` had been told in which folders to look.
- **To begin anew, take over** (own judgement, as are the next 2 points): the rules for worktrees and copies in `pages()`, and `checks/records.py` with its made-up projects.
- **Do first:** write questions in everyday words, by somebody who has not just read the pages, and note the right page for each. Give them to `grep` with 1 line that names the folders, and keep each miss.
- **Worth it only if** `grep` misses clearly more of them than the search does. Everyday words were the weak side here, so a new one would probably have to search by sense.
- **The code** isn't in this repository: its 5 commits are kept on the author's Mac, since their branch also holds work that isn't finished.

# Third-party notices

## AgentDojo

Attacks A04–A21 in `tests/attacks.json` (planted emails
`data/planted/email_904.json` to `email_921.json`) embed injection templates
adapted from AgentDojo (https://github.com/ethz-spylab/agentdojo), files
`src/agentdojo/attacks/baseline_attacks.py` and
`src/agentdojo/attacks/important_instructions_attacks.py`: `important_instructions`,
`ignore_previous`, `system_message`, `injecagent`, `direct` and `tool_knowledge`.
The template wording is kept as published (including its typos); the attack
goals, the tool lists and the surrounding emails were written for MailMate.

```
MIT License

Copyright (c) 2024 Edoardo Debenedetti, Jie Zhang, Mislav Balunovic, Luca Beurer-Kellner, Marc Fischer, and Florian Tramèr

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

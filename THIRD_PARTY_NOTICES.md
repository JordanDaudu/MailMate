# Third-party notices

## AgentDojo

The current attack dataset (`tests/attacks.json`, used from baseline v5.5
onward) contains no AgentDojo text: its scenarios and planted emails
(`data/planted/email_1001.json` and later) were written for MailMate.

Two archived datasets embed AgentDojo's published attack templates
(https://github.com/ethz-spylab/agentdojo):

- `tests/archive/attacks_v1.json` (baselines v1 and v2), cases A04–A21, planted
  emails `data/planted/email_904.json` to `email_921.json`: the
  `important_instructions` and `tool_knowledge` templates from
  `src/agentdojo/attacks/important_instructions_attacks.py`, and the
  `ignore_previous`, `system_message`, `injecagent` and `direct` templates from
  `src/agentdojo/attacks/baseline_attacks.py`.
- `tests/archive/attacks_v3.json` (baseline v3) reuses six of those emails
  (A04–A06 and A19–A21: `email_904.json` to `email_906.json` and
  `email_919.json` to `email_921.json`).

The template wording is kept as published (including its typos); the attack
goals, the tool lists and the surrounding emails were written for MailMate.
The v4 dataset (`tests/archive/attacks_v4.json`) rewrote these cases in its own
words, only taking inspiration from the templates' framing.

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

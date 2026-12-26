/* The checks of each person, in public sessions: docs/research.md, section 1. The letter is the agent that they use most. Then, what
   happened to the exit code: kept, lost in tail, in grep, in head, in another reader, under another command, under `||`. */
const AGENTS={a:'Claude Code',b:'Pi',c:'Codex CLI',d:'OpenCode',e:'Gemini CLI'};
const CHECKS=`c541 0 0 0 0 1,b133 145 35 25 1 0 3,a105 122 22 29 5,b200 35,e219 0 0 1 1,d187 8 0 0 0 7,c149,a65 10 51 5 9 1 2,b45 15 62 19 0 0 2,b124 1,
b35 45 31 1 0 3,b39 42 18 0 0 1,b79 7 1,d42 2 0 1 22 18,b58 5 0 4,b42 0 0 2 0 3,b44 0 1 0 2,a3 36 0 1,b21 3 2 2,a1 20 0 0 0 5,a24 0 1,a10 6 9,
a11 5 8 1,a12 12,a2 18 2 2,b21 1 0 1,a20,a1 12 2 2,a0 4 12,c16,b5 0 0 7 0 0 4,a9 2 0 4,c15,a1 9 2 0 1,a0 11 1 1,b12,a11,a3 8,a1 8 2,a0 7 4,
a0 7 3 0 0 1,b2 4 0 5,a6 1 3,a2 8,a1 9,a0 10,a0 8 2,a0 6 4,a6 0 3,a8 0 0 0 0 1,e9,a8,a3 5,a7 0 1,a3 5,a0 8,a0 8,a1 6 1,a2 2 2 0 2,a7 0 1,a0 0 8,
c6 2,b8,b0 3 3 2,a7,a6 0 1,b6 0 0 1,a6,a6,a6,a6,a6,a4 2,a3 0 0 3,a0 5 0 1,b6,b6,a5,a5,a5,a5,a4 1,a2 3,a0 1 4,a4 0 0 1,a3 1 0 1,a0 2 0 3,c5,a4,a4,
a4,a2 2,a2 2,a3 0 1,a2 0 1 1,a3 1,a3 1,a1 3,a0 3 0 1,a0 0 0 4,c4,b4,a3,a3,a3,a2 0 0 1,a0 3,a0 3,a0 3,a0 3,a0 3,a0 3,a0 3,a0 1 2,a0 1 0 2,
a2 0 0 1,a0 0 2 1,d3,b3,b3,a2,a2,a2,a2,a2,a2,a2,a2,a2,a2,a2,a2,a2,a1 0 1,a0 2,a0 2,a0 2,a0 2,a0 2,a0 2,a0 2,a1 0 0 1,a0 0 1 1,a0 0 0 2,c2,d2,b2,
b2,b2,b2,a1,a1,a1,a1,a1,a1,a1,a0 1,a0 1,a0 1,a0 1,a0 1,a0 1,a0 0 1,a0 0 0 1,e1,d1,d1`.split(/,\s*/).map(p=>({agent:AGENTS[p[0]],
 checks:p.slice(1).split(' ').flatMap((n,why)=>Array(+n).fill(why))}));

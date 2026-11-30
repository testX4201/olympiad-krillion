#!/bin/sh
# run_player.sh <name> "<who this player is>" "<space-separated prompt ids>"
cd "$(dirname "$0")/../../.." || exit 1
NAME="$1"; WHO="$2"; IDS="$3"
dsh headless "You are play-testing a quiz game by typing answers, in character. Character: $WHO

The game shows an open-ended prompt and you type ONE answer; it says ACCEPTED, CLOSE (spelling) or REJECTED. Rarer correct answers score more.

How to play, from the current folder, using only these shell commands:
  ./play list                                         shows every prompt id, its title and scope
  ./play try <prompt-id> \"<your answer>\" --as $NAME    submits one answer

Rules:
- Do NOT open, read, grep or list any file in this project. Do not look at the answer data. Only run ./play. This is a test of whether a real person's answers get accepted, so looking would ruin it.
- Play these prompts, in this order: $IDS
- For each prompt give 12 different answers that your character would really know and type from memory: start with the obvious ones, then the less common ones, then the most obscure real ones you know. Type them the way a person would in a hurry (short forms are fine, e.g. just the surname of a theorem).
- Only give answers that are real and correct. Never make something up to see what happens.
- If the game says CLOSE, fix the spelling once and try again.
- For prompts that want a code (a year plus a problem label), give ones you actually remember.
When you have finished every prompt, reply with one line per prompt: prompt id, how many accepted, and the answers that were REJECTED even though you are confident they are correct." > "data/bank/playtests/$NAME.log" 2>&1
echo "exit $?" >> "data/bank/playtests/$NAME.log"

# Zoom Speaking Time

A small Python command-line app that estimates how much time each person spent speaking in a Zoom transcript.

## Usage

```text
python speaking_time.py path/to/transcript.txt
```

The output starts with the transcript filename, then lists speakers from greatest to least estimated speaking time. Each row includes the speaking time, fraction of the meeting, and total number of speakers.

The parser accepts common Zoom-style lines:

```text
00:00:00 Alice: Welcome everyone
00:00:10 Bob: Thanks
00:00:25 Alice: Goodbye
```

Example output for that transcript:

```text
/path/to/transcript.txt
Speaker    Time speaking    Fraction of meeting    Number of speakers
Bob        00:00:15.000    60.00%                 2
Alice      00:00:10.000    40.00%                 2
Total meeting time    00:00:25.000
```

It also accepts Zoom closed-caption exports where the speaker and timestamp are on one line and the spoken text follows:

```text
[ Alice ] 15:05:35
Hello?
```

Whitespace inside the brackets is optional, so `[Alice] 15:05:35` is accepted as well. WebVTT-style cues with explicit start and end timestamps are also supported. For transcript lines with only start timestamps, a speaker's estimated duration is the time from that line's timestamp to the next timestamp. Therefore, the final such line has no additional duration unless the transcript contains an explicit end timestamp.

The application uses only the Python standard library and requires Python 3.10 or newer.

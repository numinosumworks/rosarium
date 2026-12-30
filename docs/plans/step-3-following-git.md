# Steps 3 and 4: following Git, and what waits for the owner

Both are in one plan, because one round of work does both.

## One round

One thread does everything that changes the cluster. Every minute, or when a tool asks:

1. Fetch the branch. When that is not possible, keep the last commit and say how old it is.
2. Choose the commit: the one that is held, or the newest. When its files are not valid, the last one stays.
3. Take the files of every app from that commit, except for apps that went back.
4. Compare, sort out what waits for the owner, and apply the rest. Before each single change, look for the emergency stop.
5. Look at the health of every app.

What a round does depends only on files on the disk and the cluster. So after a crash, the next round goes on where the last one stopped.

## Going back

- **On trial:** an app whose files differ from those with which it last worked. It must be healthy for 20 seconds without a break, within ten minutes.
- **An app that fails** gets its files from the commit in which it last worked. The others stay at the new commit.
- **It is tried again** when a new commit changes its folder, or after `continue`.
- **An app that never worked** stays as it is, and is reported. Removing it would delete things, and nothing better is known.
- **An app that breaks later,** without a new commit, is only reported. Older files would not help.
- **Time without the cluster** does not count, nor does time with the emergency stop.

## Put back too often

When the same object is changed by something else for the third time in an hour, Rosarium leaves it and names what changed it.

## What waits

`src/risk.blood` decides, for every change and wherever it comes from: a commit, going back, `hold` or another repository. It looks at what the cluster has now, not at the text of the commit.

- Every delete of a namespace, a resource type, or a volume and the claim for one.
- Every delete that takes stored data with it: a StatefulSet that deletes its volumes, or an object whose program made a claim that belongs to it.
- Making a StatefulSet smaller when it deletes volumes then.
- More than five deletes together, and every delete when the repository has no apps left.
- A delete that waited once, until it is confirmed or its file is back. Otherwise, a second commit could bring the number below six.
- Every object that something else made.

The owner confirms a number. It stands for exact changes in one commit: the unique number of each object, what differs and what is lost. When any of that changes, it waits again.

## Git

- A bare copy, so no file of the repository is ever on the disk under its own name, and no filter, hook or submodule runs.
- Only `https` and `ssh`. A local folder only works with an option for tests.
- Links in `apps/` make a commit invalid.
- When the branch no longer contains the last commit, that waits for the owner as well.

## Tasks, tests first

- [x] Git: addresses, fetching, reading files, history
- [x] Health of every kind of app
- [x] What waits
- [x] The round, with state on the disk
- [x] `tools/follow-test.py` with the pretend cluster: new commits, going back, changes by hand, and 100 force-stops
- [x] The same with real k3s

## End check

All tests pass on both processors, also after a force-stop at any moment.

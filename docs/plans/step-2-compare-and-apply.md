# Step 2: compare and apply

## Decisions

- **Folders:** each folder in `apps/` is one app: `apps/photos/*.yaml`, `*.yml` and `*.json`, also in folders inside it. Everything else in the repository is ignored.
- **The name of an object** is its group, kind, namespace and name. Two files that name the same object make the commit invalid.
- **Values follow `kubectl`,** not YAML 1.2, where the two differ: `0644` is octal, and `yes`, `no`, `on` and `off` are true or false.
- **A preview** asks the cluster for each object as it is, and for the same object after a dry run. The difference between the two is what would change, also after a change by hand.
- **An object is Rosarium's own** only when its unique number is in Rosarium's list on the disk and the cluster names Rosarium as a manager of its fields. A label or a name proves nothing.
- **Before an object is made,** Rosarium writes down that it will. After a crash it can tell its own new object from one that somebody else made.
- **Order:** namespaces, resource types, accounts and rights, settings and secrets, storage, services, apps, jobs, and everything else last. Deletes go in the other direction.
- **What cannot be changed in place,** such as the selector of a Deployment, makes the commit invalid. Rosarium never deletes an object to change it.
- **Refused in a file:** `ownerReferences`, `uid`, `resourceVersion`, `managedFields`, `generateName` and `deletionTimestamp`. An owner that does not exist would make the cluster delete the object.

## Facts

- An object in a namespace that does not exist yet cannot be previewed: the cluster answers 404 (step 1). Such an object is checked in the namespace `default` under another name.
- A patch with a `uid` is refused when the object has another one. So nothing that was made again by somebody else can be changed by accident.

## Tasks, tests first

- [ ] Values from YAML and JSON, and the difference between two of them
- [ ] Objects from files, and what is refused
- [ ] The cluster: kinds, preview, apply, delete, and which errors mean what
- [ ] The plan: order, ownership, own list on the disk
- [ ] A pretend cluster for tests, and `tools/cluster-test.py` with real k3s

## End check

`tools/cluster-test.py` on GitHub: the result in k3s is the same as in the files, a second run changes nothing, and objects that something else made stay as they are.

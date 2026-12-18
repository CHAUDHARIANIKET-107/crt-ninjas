# OpenShift CI Login — Setup Guide

How to give GitHub Actions a **non-expiring** login to the OpenShift cluster so the
`Deploy to OpenShift` workflows don't fail with
`error: The token provided is invalid or expired`.

## Why

A personal `oc login` token expires (~24h). CI must use a **service-account token**,
which does not expire.

## Cluster details

| Setting                | Value                                                     |
| ---------------------- | -------------------------------------------------------- |
| `OPENSHIFT_SERVER`     | `https://api.dbhackathon.swedencentral.aroapp.io:6443`   |
| `OPENSHIFT_NAMESPACE`  | `crit-ninjas-official`                                    |
| CI service account     | `github-actions`                                         |

## One-time setup

### 1. Install the `oc` CLI (Windows)

Download, unzip, and add to PATH:

```powershell
$dest = "$env:USERPROFILE\oc-cli"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Invoke-WebRequest -Uri "https://mirror.openshift.com/pub/openshift-v4/clients/ocp/4.17.0/openshift-client-windows.zip" -OutFile "$dest\oc.zip"
Expand-Archive -Path "$dest\oc.zip" -DestinationPath $dest -Force
$env:Path = "$dest;" + $env:Path
oc version --client
```

### 2. Log into the cluster

In the OpenShift Console: top-right → your name → **Copy login command** → **Display Token**,
then run the shown command:

```powershell
oc login --token=sha256~<YOUR_PERSONAL_TOKEN> --server=https://api.dbhackathon.swedencentral.aroapp.io:6443
```

### 3. Create the CI service account + roles

```powershell
oc create sa github-actions -n crit-ninjas-official
oc policy add-role-to-user edit -z github-actions -n crit-ninjas-official
oc policy add-role-to-user system:image-builder -z github-actions -n crit-ninjas-official
```

> Skip any "already exists" errors. The `add-role-to-user` commands need project-admin
> rights — if you get `Forbidden`, ask a project admin to run them (or confirm the roles
> are already in place with `oc auth can-i create builds --as=system:serviceaccount:crit-ninjas-official:github-actions -n crit-ninjas-official`).

### 4. Create the non-expiring token secret

```powershell
oc apply -f openshift/github-actions-token.yaml
```

### 5. Read the token value

```powershell
oc get secret github-actions-token -n crit-ninjas-official -o jsonpath='{.data.token}' | base64 -d
```

> On PowerShell (no `base64`):
> ```powershell
> $t = oc get secret github-actions-token -n crit-ninjas-official -o jsonpath='{.data.token}'
> [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($t))
> ```

### 6. Configure GitHub

Repo → **Settings → Secrets and variables → Actions**:

- **Secret** `OPENSHIFT_TOKEN` = token from step 5
- **Variable** `OPENSHIFT_SERVER` = `https://api.dbhackathon.swedencentral.aroapp.io:6443`
- **Variable** `OPENSHIFT_NAMESPACE` = `crit-ninjas-official`

### 7. Re-run the workflow

Both the backend and frontend deploy workflows share the single `OPENSHIFT_TOKEN`
secret, so updating it once fixes both.

## Notes

- The token is tied to the `github-actions` service account and **does not expire**.
- It is scoped to the `crit-ninjas-official` namespace only (no cluster-admin).
- To revoke and regenerate:
  ```powershell
  oc delete secret github-actions-token -n crit-ninjas-official
  oc apply -f openshift/github-actions-token.yaml
  ```

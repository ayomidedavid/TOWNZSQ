Param(
    [string]$Message = "Update"
)

# Ensure we're in a git repo
if (-not (git rev-parse --is-inside-work-tree 2>$null)) {
    Write-Error "Not a git repository"
    exit 1
}

$branch = git rev-parse --abbrev-ref HEAD

# Stage all changes
git add -A

# Commit only if there are changes
$changes = git status --porcelain
if (-not [string]::IsNullOrEmpty($changes)) {
    git commit -m $Message
} else {
    Write-Host "No changes to commit"
}

# Push current branch to origin
git push -u origin $branch

Write-Host "Pushed branch: $branch"

# unreduced-pandas-full-project-context: pandas: 17 false-positive records that depend on full-project context

- Records: PA137, PA138, PA140, PA141, PA142, PA143, PA144, PA145, PA146, PA149, PA150, PA152, PA153, PA159, PA160, PA161, PA162
- Responsible commit: 
- Rule(s): 
- Status: unreduced

## Notes

These warnings appear when the file is analysed alone on 1.1.414 as well, but not in the full-project release run, so the transition depends on full-project checking context and cannot be reproduced standalone.

Most common attribution notes:
- (17 records) This int-related warning also appears when the exact packaged 1.1.414 baseline analyzes range.py alone, but not in a fresh replay of the full baseline workload. The single-file and full-workload analy

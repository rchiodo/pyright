# unreduced-pandas-b57fefae2: pandas: 48 false-positive records attributed to b57fefae2 (call-site return inference), categorical code

- Records: PA342, PA343, PA344, PA345, PA346, PA347, PA348, PA349, PA350, PA351, PA352, PA353, PA354, PA355, PA356, PA357, PA358, PA359, PA360, PA361, PA362, PA363, PA364, PA365, PA366, PA367, PA368, PA369, PA370, PA371, PA372, PA373, PA374, PA375, PA376, PA377, PA378, PA379, PA380, PA381, PA382, PA383, PA384, PA385, PA386, PA387, PA388, PA389
- Responsible commit: b57fefae2
- Rule(s): 
- Status: unreduced

## Notes

pandas_categorical_replay.py reproduces these warnings at b57fefae2 and main but not at the exact parent. The inferred types come from pandas' unannotated categorical internals with numpy; no stdlib-only reduction was found.

Most common attribution notes:
- (48 records) pandas_categorical_replay.py reproduced all 48 original warnings at b57fefae2 and main, and none at the exact parent bd343ad2a or baseline.

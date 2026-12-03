# unreduced-pandas-824f8ab0b: numpy stubs name the removed builtin alias `ellipsis`; typeshed #11874 deleted it, so ndarray.__getitem__ overload 3 accepts any key and returns ndarray[Any, Unknown]

- Records: PA2, PA3, PA4, PA6, PA7, PA13, PA14, PA30, PA31, PA34, PA44, PA45, PA54, PA55, PA56, PA57, PA58, PA59, PA61, PA62, PA63, PA64, PA65, PA66, PA67, PA68, PA69, PA70, PA72, PA74, PA77, PA78, PA80, PA82, PA85, PA135, PA139, PA148, PA156, PA158, PA173, PA174, PA175, PA176, PA185, PA188, PA189, PA191, PA195, PA251, PA253, PA258, PA266, PA287, PA289, PA297, PA303, PA305, PA307, PA310, PA312, PA313, PA314, PA317, PA327, PA329, PA338, PA339, PA341, PA392, PA393, PA394, PA395, PA397, PA409, PA411, PA413, PA414, PA415, PA418, PA420, PA422, PA429, PA430, PA433, PA436, PA437, PA438, PA439, PA440, PA441, PA442, PA443, PA444, PA445, PA446, PA447, PA448, PA451, PA453, PA454, PA455, PA456, PA457, PA459, PA460, PA463, PA467, PA468, PA469, PA470, PA472, PA473, PA474, PA475, PA476, PA477, PA478, PA479, PA480, PA481, PA482, PA483, PA484, PA485, PA486, PA487, PA490, PA491, PA493, PA495, PA497, PA499, PA500, PA505, PA509, PA510, PA511, PA517, PA519, PA521, PA522, PA523, PA524, PA525, PA526, PA527, PA528, PA529, PA531, PA533, PA535, PA537, PA543, PA545, PA547, PA548, PA549, PA550, PA551, PA552, PA553, PA554, PA555, PA556, PA557, PA558, PA559, PA560, PA561, PA562, PA563, PA565, PA566, PA567, PA574, PA575, PA576, PA577, PA578, PA579, PA580, PA581, PA586, PA588, PA589, PA590, PA593, PA596, PA597, PA599, PA600, PA602, PA605, PA608, PA611, PA614, PA617, PA620, PA621, PA623, PA626, PA627, PA628, PA629, PA630, PA631, PA632, PA633, PA634, PA635, PA636, PA637, PA638, PA640, PA641, PA642, PA643, PA646, PA647, PA649, PA651, PA653, PA655, PA657, PA659, PA661, PA664, PA666, PA667, PA668, PA670, PA672, PA675, PA677, PA679, PA680, PA681, PA682, PA683, PA684, PA685, PA686, PA687, PA688, PA689, PA707, PA708, PA716, PA717, PA718, PA727, PA728, PA729, PA730, PA731, PA732, PA733, PA734, PA735, PA736, PA737, PA738, PA739, PA740, PA741, PA742, PA745, PA747, PA749, PA752, PA753, PA756, PA759, PA762, PA765, PA766, PA767, PA769, PA770, PA771, PA772, PA773, PA774, PA775, PA776, PA777, PA778, PA781, PA783, PA785, PA787, PA788, PA789, PA794, PA795, PA796, PA797, PA798, PA799, PA800, PA801, PA802, PA803, PA804, PA807, PA809, PA811, PA813, PA815, PA816, PA817, PA818, PA819, PA821, PA824, PA826, PA829, PA830, PA831, PA832, PA833, PA834, PA835, PA836, PA837, PA838, PA839, PA840, PA841, PA842, PA843, PA844, PA845, PA846, PA847, PA848, PA849, PA850, PA851, PA852, PA853, PA855, PA857, PA859, PA863, PA865, PA866, PA867, PA868, PA870, PA871, PA872, PA874, PA875, PA876, PA878, PA879, PA880, PA881, PA885, PA891, PA892, PA893, PA894, PA898, PA899, PA901, PA902, PA904, PA906, PA907, PA908, PA911, PA912, PA913, PA920, PA923, PA925, PA927, PA929, PA931, PA932, PA936, PA939, PA942, PA943, PA944, PA945, PA947, PA950, PA951, PA953, PA954, PA955, PA956, PA957, PA958, PA959, PA960, PA961, PA962, PA963, PA968, PA969, PA975, PA977, PA979, PA980, PA982, PA984, PA985, PA994, PA997, PA999, PA1001, PA1017, PA1018, PA1019, PA1020, PA1021, PA1023, PA1024, PA1025, PA1026, PA1027, PA1028, PA1030, PA1031, PA1033, PA1034, PA1035, PA1036, PA1037, PA1043, PA1044, PA1045, PA1046, PA1047, PA1048, PA1051, PA1052, PA1053, PA1054, PA1055, PA1056, PA1057, PA1058, PA1059, PA1060, PA1061, PA1062, PA1063, PA1066, PA1067, PA1069, PA1070, PA1072, PA1074, PA1076, PA1078, PA1079, PA1080, PA1083, PA1085, PA1086, PA1088, PA1090, PA1091, PA1092, PA1093, PA1094, PA1095, PA1097, PA1099, PA1101, PA1103, PA1104, PA1105, PA1108, PA1110, PA1114, PA1115, PA1137, PA1138, PA1139, PA1140, PA1141, PA1142, PA1148, PA1149, PA1150, PA1151, PA1155
- Responsible commit: 824f8ab0b
- Rule(s): reportAttributeAccessIssue
- Status: verified

## Notes

Typeshed #11874 (824f8ab0b) removed the compatibility alias `ellipsis = EllipsisType` from builtins.pyi. numpy 2.1.3 annotates ndarray.__getitem__ overload 3 with the bare builtin `ellipsis`, so that parameter now contains Unknown and accepts an object/Hashable key. Before, such keys matched no overload (Unknown result); now they select overload 3 and return ndarray[Any, Unknown]. pandas helpers with inferred return types (e.g. Series._get_value, hence Series.__getitem__) gain an ndarray arm, and later Series/Index attribute uses on it are reported. fakenp.pyi reproduces the numpy overload; parent d4b91d37b matches release.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.12):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:13:16 - error: Argument of type "object" cannot be assigned to parameter "key" of type "slice[Any, Any, Any] | ellipsis | SupportsIndex | None" in function "__getitem__"
  Type "object" is not assignable to type "slice[Any, Any, Any] | ellipsis | SupportsIndex | None"
    "object" is not assignable to "None"
    "object" is not assignable to "slice[Any, Any, Any]"
    "object" is not assignable to "EllipsisType"
    "object" is incompatible with protocol "SupportsIndex"
      "__index__" is not present (reportArgumentType)
main.py:13:16 - error: No overloads for "__getitem__" match the provided arguments (reportCallIssue)
main.py:18:17 - information: Type of "result" is "Unknown"
main.py:5:17 - error: Argument of type "object" cannot be assigned to parameter "key" of type "slice[Any, Any, Any] | ellipsis | SupportsIndex | None" in function "__getitem__"
  Type "object" is not assignable to type "slice[Any, Any, Any] | ellipsis | SupportsIndex | None"
    "object" is not assignable to "None"
    "object" is not assignable to "slice[Any, Any, Any]"
    "object" is not assignable to "EllipsisType"
    "object" is incompatible with protocol "SupportsIndex"
      "__index__" is not present (reportArgumentType)
main.py:5:17 - error: No overloads for "__getitem__" match the provided arguments (reportCallIssue)
main.py:5:17 - information: Type of "a[label]" is "Unknown"
```

## Output on main 2981f9f1ce

```
main.py:18:17 - information: Type of "result" is "ndarray[Unknown]"
main.py:19:12 - error: Cannot access attribute "index" for class "ndarray[Unknown]"
  Attribute "index" is unknown (reportAttributeAccessIssue)
main.py:5:17 - information: Type of "a[label]" is "ndarray[int]"
```

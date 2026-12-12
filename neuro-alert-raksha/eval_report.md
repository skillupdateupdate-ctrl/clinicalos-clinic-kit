## Rule agreement · 15/15 (100.00%)

Synthetic software checks only. Clinical sensitivity unknown.

|Change|Expected|Observed|Pass|
|---|---|---|---|
|Baseline|Routine|Routine|True|
|{'fatigue': 5}|Routine|Routine|True|
|{'travel': True}|Routine|Routine|True|
|{'spo2': 95}|Routine|Routine|True|
|{'drift': -14}|Routine|Routine|True|
|{'cough': 'Weak'}|Clinical Review Needed|Clinical Review Needed|True|
|{'fatigue': 7}|Clinical Review Needed|Clinical Review Needed|True|
|{'infection': True}|Clinical Review Needed|Clinical Review Needed|True|
|{'drift': 18}|Clinical Review Needed|Clinical Review Needed|True|
|{'spo2': 94}|Clinical Review Needed|Clinical Review Needed|True|
|{'breathing': True}|Urgent Nocturnal Red Flag|Urgent Nocturnal Red Flag|True|
|{'spo2': 92}|Urgent Nocturnal Red Flag|Urgent Nocturnal Red Flag|True|
|{'swallow': True}|Urgent Nocturnal Red Flag|Urgent Nocturnal Red Flag|True|
|{'cough': 'Ineffective'}|Urgent Nocturnal Red Flag|Urgent Nocturnal Red Flag|True|
|{'breathing': True, 'spo2': 100}|Urgent Nocturnal Red Flag|Urgent Nocturnal Red Flag|True|

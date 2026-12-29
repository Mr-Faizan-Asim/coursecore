"""Demo catalogue used by ``manage.py seed_demo``.

All people and organisations here are fictional.
"""

CATEGORIES = [
    ("Data Science", "Analyse data and communicate insight."),
    ("Web Development", "Build modern web applications."),
    ("Cloud & DevOps", "Ship and operate software reliably."),
    ("AI & Machine Learning", "Teach computers to learn from data."),
    ("Design", "Research, prototype and craft experiences."),
]

INSTRUCTORS = [
    ("maya.chen@coursecore.dev", "Maya", "Chen", "Lead Data Scientist"),
    ("daniel.okafor@coursecore.dev", "Daniel", "Okafor", "Staff Platform Engineer"),
    ("sofia.rossi@coursecore.dev", "Sofia", "Rossi", "Principal Product Designer"),
]

STUDENTS = [
    ("student@coursecore.dev", "Sam", "Taylor"),
    ("priya.nair@coursecore.dev", "Priya", "Nair"),
    ("leo.martins@coursecore.dev", "Leo", "Martins"),
    ("hana.sato@coursecore.dev", "Hana", "Sato"),
    ("omar.haddad@coursecore.dev", "Omar", "Haddad"),
    ("grace.kim@coursecore.dev", "Grace", "Kim"),
    ("lucas.weber@coursecore.dev", "Lucas", "Weber"),
    ("amara.obi@coursecore.dev", "Amara", "Obi"),
    ("noah.fischer@coursecore.dev", "Noah", "Fischer"),
    ("zoe.laurent@coursecore.dev", "Zoe", "Laurent"),
    ("ethan.brooks@coursecore.dev", "Ethan", "Brooks"),
]

COURSES = [
    {
        "title": "Python for Data Analysis",
        "owner": "maya.chen@coursecore.dev",
        "category": "Data Science",
        "level": "beginner",
        "status": "published",
        "cover_color": "#0f766e",
        "tags": ["python", "pandas", "data"],
        "summary": "Go from zero to confident data wrangling with Python, pandas and matplotlib.",
        "description": (
            "This hands-on course teaches you to load, clean, analyse and visualise real "
            "datasets with Python. You will learn the core of the language, master the pandas "
            "DataFrame and finish by telling a clear story with charts."
        ),
        "modules": [
            (
                "Getting started with Python",
                "The language features you need for data work.",
                [
                    (
                        "Why Python for data?",
                        "## Why Python?\n\nPython is the most popular language for data analysis because "
                        "it is readable, free and backed by a huge ecosystem of libraries. Libraries such "
                        "as NumPy, pandas and matplotlib turn Python into a complete analytics toolkit.\n\n"
                        "## The notebook workflow\n\nMost analysts work in Jupyter notebooks. A notebook mixes "
                        "code cells, their output and Markdown notes, which makes analysis reproducible and "
                        "easy to share. Run cells top to bottom so the state of your variables stays predictable.",
                    ),
                    (
                        "Variables, types and collections",
                        "## Variables and types\n\nA variable is a name bound to a value. Python is dynamically "
                        "typed: the type belongs to the value, not the name. The core scalar types are int, "
                        "float, str and bool.\n\n## Collections\n\nA list is an ordered, mutable sequence written "
                        "with square brackets. A dictionary maps keys to values and is written with curly braces; "
                        "dictionaries are ideal for records such as one row of data. A tuple is an immutable "
                        "sequence, often used for fixed pairs like coordinates.",
                    ),
                    (
                        "Functions and control flow",
                        "## Functions\n\nA function packages reusable logic. Define one with the def keyword, give "
                        "it parameters and return a result. Small, well-named functions make analysis code easy "
                        "to test.\n\n## Loops and comprehensions\n\nA for loop repeats work for each item in a "
                        "collection. A list comprehension builds a new list in a single readable expression, for "
                        "example squares = [x * x for x in numbers]. Prefer vectorised pandas operations over "
                        "loops when working with large tables.",
                    ),
                ],
            ),
            (
                "Working with pandas",
                "Load, inspect, clean and reshape tabular data.",
                [
                    (
                        "The DataFrame",
                        "## What is a DataFrame?\n\nA DataFrame is a two-dimensional table with labelled rows and "
                        "columns. Each column is a Series with a single data type. You usually create one with "
                        "pd.read_csv, which reads a CSV file into memory.\n\n## Inspecting data\n\nUse df.head() to "
                        "preview rows, df.info() to see column types and missing values, and df.describe() for "
                        "summary statistics such as mean, standard deviation and quartiles.",
                    ),
                    (
                        "Cleaning messy data",
                        "## Missing values\n\nReal data has gaps. df.isna().sum() counts missing values per column. "
                        "You can drop incomplete rows with dropna or fill gaps with fillna, for example using the "
                        "column median. Always record which strategy you chose and why.\n\n## Fixing types and "
                        "duplicates\n\nConvert text dates with pd.to_datetime and numbers stored as text with "
                        "pd.to_numeric. Remove repeated records with drop_duplicates. Cleaning is often 80% of an "
                        "analysis, so invest in it.",
                    ),
                    (
                        "Grouping and aggregation",
                        "## Split-apply-combine\n\nThe groupby method splits a DataFrame into groups, applies a "
                        "function to each group and combines the results. For example "
                        "df.groupby('region')['sales'].sum() totals sales per region.\n\n## Pivot tables\n\n"
                        "pivot_table reshapes data so one variable becomes the columns, which is perfect for "
                        "comparison tables. Use agg to compute several statistics at once, such as mean and count.",
                    ),
                ],
            ),
            (
                "Visualising data",
                "Turn numbers into clear, honest charts.",
                [
                    (
                        "Charts with matplotlib",
                        "## The figure and axes\n\nmatplotlib draws on a Figure that contains one or more Axes. "
                        "Create them with fig, ax = plt.subplots() and call methods like ax.plot, ax.bar and "
                        "ax.scatter.\n\n## Choosing a chart\n\nUse a line chart for trends over time, a bar chart "
                        "to compare categories and a scatter plot to show the relationship between two numeric "
                        "variables. A histogram shows the distribution of a single variable.",
                    ),
                    (
                        "Telling a story with data",
                        "## Lead with the insight\n\nA good chart answers one question. Put the takeaway in the "
                        "title, label axes with units and remove clutter such as heavy gridlines.\n\n## Honesty "
                        "matters\n\nStart bar chart axes at zero, avoid 3D effects and be careful with dual axes, "
                        "which can mislead readers. Always state the data source.",
                    ),
                ],
            ),
        ],
        "assignments": [
            (
                "Clean and summarise a sales dataset",
                "Load the provided sales CSV, handle missing values, fix data types and produce a summary "
                "of total sales per region with a short written interpretation.",
                "Data cleaning choices are explained\nCorrect use of groupby and aggregation\n"
                "Clear written interpretation\nCode is readable and reproducible",
                3,
            ),
            (
                "Visual story: one dataset, three charts",
                "Choose a public dataset and create three charts that tell a coherent story. Explain why "
                "each chart type fits the question it answers.",
                "Appropriate chart types\nHonest, well-labelled visuals\nNarrative ties charts together",
                12,
            ),
        ],
        "quiz": (
            "pandas essentials",
            [
                (
                    "Which function reads a CSV file into a DataFrame?",
                    ["pd.read_csv", "pd.load", "pd.open_csv", "pd.DataFrame.csv"],
                    0,
                    "pd.read_csv loads a CSV file into a DataFrame.",
                ),
                (
                    "What does df.isna().sum() return?",
                    [
                        "The total of each numeric column",
                        "The count of missing values per column",
                        "The number of duplicate rows",
                        "The data type of each column",
                    ],
                    1,
                    "isna marks missing cells; summing counts them per column.",
                ),
                (
                    "Which method implements split-apply-combine?",
                    ["merge", "pivot", "groupby", "concat"],
                    2,
                    "groupby splits data into groups before applying a function.",
                ),
                (
                    "Which chart best shows a trend over time?",
                    ["Pie chart", "Line chart", "Histogram", "Box plot"],
                    1,
                    "Line charts emphasise change across an ordered time axis.",
                ),
            ],
        ),
    },
    {
        "title": "Modern React Development",
        "owner": "sofia.rossi@coursecore.dev",
        "category": "Web Development",
        "level": "intermediate",
        "status": "published",
        "cover_color": "#2563eb",
        "tags": ["react", "javascript", "frontend"],
        "summary": "Build fast, accessible user interfaces with components, hooks and modern data fetching.",
        "description": (
            "Learn how professional teams build React applications today: composable components, "
            "predictable state, effects done right, data fetching with caching and performance tuning."
        ),
        "modules": [
            (
                "Components and JSX",
                "Think in components.",
                [
                    (
                        "Thinking in components",
                        "## Components\n\nA React component is a function that returns UI described in JSX. Break "
                        "a page into a tree of small components, each responsible for one thing. Props pass data "
                        "from a parent component to its children, and props are read-only.\n\n## Composition\n\n"
                        "Prefer composition over inheritance: pass children or render props to make components "
                        "flexible without deep class hierarchies.",
                    ),
                    (
                        "JSX in depth",
                        "## What JSX compiles to\n\nJSX is syntax sugar for function calls that create React "
                        "elements. Use curly braces to embed JavaScript expressions. Attributes use camelCase, "
                        "so class becomes className.\n\n## Lists and keys\n\nWhen rendering a list with map, give "
                        "each item a stable key prop. Keys help React's reconciliation algorithm match elements "
                        "between renders; avoid using the array index when the list can be reordered.",
                    ),
                ],
            ),
            (
                "State and effects",
                "Make components interactive and synchronise with the outside world.",
                [
                    (
                        "State with useState",
                        "## Local state\n\nThe useState hook gives a component memory. It returns the current value "
                        "and a setter; calling the setter schedules a re-render. Treat state as immutable: create "
                        "new objects and arrays instead of mutating them.\n\n## Lifting state up\n\nWhen two "
                        "components need the same data, move the state to their closest common parent and pass "
                        "it down with props.",
                    ),
                    (
                        "Effects with useEffect",
                        "## Synchronising with external systems\n\nuseEffect runs code after render to synchronise "
                        "with something outside React, such as a subscription or the document title. The "
                        "dependency array controls when the effect re-runs.\n\n## Cleanup\n\nReturn a cleanup "
                        "function from the effect to unsubscribe or cancel work. You might not need an effect at "
                        "all: derived values can be calculated during render.",
                    ),
                    (
                        "Custom hooks",
                        "## Reusing logic\n\nA custom hook is a function whose name starts with use and that calls "
                        "other hooks. Custom hooks let you share stateful logic, such as reading from local "
                        "storage or tracking window size, without changing the component tree.\n\n## Rules of "
                        "hooks\n\nOnly call hooks at the top level of a component or custom hook, never inside "
                        "loops or conditions, so React can preserve their order between renders.",
                    ),
                ],
            ),
            (
                "Data fetching and performance",
                "Load server data efficiently and keep the UI fast.",
                [
                    (
                        "Server state with TanStack Query",
                        "## Server state is different\n\nData from an API is cached, shared and can become stale. "
                        "TanStack Query manages it with useQuery, which handles loading and error states, caching "
                        "and background refetching.\n\n## Mutations\n\nuseMutation sends changes to the server. "
                        "After a successful mutation, invalidate related queries so fresh data is refetched.",
                    ),
                    (
                        "Rendering performance",
                        "## Measure first\n\nUse the React DevTools profiler to find slow components before "
                        "optimising. Most apps are fast enough by default.\n\n## Tools\n\nmemo skips re-rendering a "
                        "component when its props are unchanged, useMemo caches an expensive calculation and "
                        "code splitting with lazy loads parts of the app only when needed.",
                    ),
                ],
            ),
        ],
        "assignments": [
            (
                "Build a filterable product list",
                "Create a React component tree that displays products, supports text search and category "
                "filters, and lifts state appropriately. Explain your component boundaries.",
                "Sensible component boundaries\nCorrect state management\nAccessible markup\n"
                "Explanation of design decisions",
                5,
            ),
            (
                "Refactor effects",
                "Take the provided component with three useEffect calls and refactor it, removing effects "
                "that are not needed and adding missing cleanup.",
                "Unnecessary effects removed\nCorrect cleanup\nBehaviour preserved",
                -2,
            ),
        ],
        "quiz": (
            "Hooks check-in",
            [
                (
                    "What does calling a useState setter do?",
                    [
                        "Mutates the value immediately",
                        "Schedules a re-render with the new value",
                        "Reloads the page",
                        "Runs every effect",
                    ],
                    1,
                    "Setters schedule a re-render with the updated state.",
                ),
                (
                    "Why should list items have stable keys?",
                    [
                        "To style them",
                        "So React can match elements between renders",
                        "To make them focusable",
                        "Keys are optional decoration",
                    ],
                    1,
                    "Keys let reconciliation identify items across renders.",
                ),
                (
                    "Where may hooks be called?",
                    [
                        "Inside loops",
                        "Inside conditions",
                        "At the top level of components or custom hooks",
                        "Anywhere",
                    ],
                    2,
                    "Hooks must be called in the same order on every render.",
                ),
            ],
        ),
    },
    {
        "title": "Docker & Kubernetes Fundamentals",
        "owner": "daniel.okafor@coursecore.dev",
        "category": "Cloud & DevOps",
        "level": "intermediate",
        "status": "published",
        "cover_color": "#7c3aed",
        "tags": ["docker", "kubernetes", "devops"],
        "summary": "Package applications as containers and run them reliably with Kubernetes.",
        "description": (
            "A practical path from your first Dockerfile to deploying a multi-service application on "
            "Kubernetes with health checks, configuration and autoscaling."
        ),
        "modules": [
            (
                "Containers with Docker",
                "Package an app and its dependencies into a portable image.",
                [
                    (
                        "Images and containers",
                        "## Images vs containers\n\nA container image is a read-only template that bundles an "
                        "application with its dependencies. A container is a running instance of an image with its "
                        "own isolated filesystem, network and processes. Containers share the host kernel, which "
                        "makes them much lighter than virtual machines.\n\n## Registries\n\nImages are stored in "
                        "registries such as GitHub Container Registry and pulled by tag, for example app:1.4.2.",
                    ),
                    (
                        "Writing a good Dockerfile",
                        "## Layers and caching\n\nEach Dockerfile instruction creates a layer. Copy dependency "
                        "manifests and install dependencies before copying source code, so the expensive install "
                        "layer is cached between builds.\n\n## Multi-stage builds\n\nA multi-stage build compiles "
                        "in one stage and copies only the artefacts into a slim runtime stage. Run the process as a "
                        "non-root user and add a HEALTHCHECK so orchestrators know when the container is healthy.",
                    ),
                    (
                        "Volumes and networking",
                        "## Persisting data\n\nContainer filesystems are ephemeral. Use a named volume to persist "
                        "database files across container restarts.\n\n## Networking\n\nContainers on the same "
                        "user-defined network can reach each other by service name using Docker's built-in DNS. "
                        "Publish a port with -p to expose a service to the host.",
                    ),
                ],
            ),
            (
                "Composing services",
                "Run multi-container applications locally.",
                [
                    (
                        "Docker Compose",
                        "## One file, many services\n\nDocker Compose describes a multi-container application in a "
                        "compose.yaml file: services, networks and volumes. docker compose up starts everything "
                        "with one command.\n\n## Startup order\n\ndepends_on with condition: service_healthy waits "
                        "for a dependency's health check, for example waiting for PostgreSQL before running "
                        "migrations.",
                    ),
                    (
                        "Configuration and secrets",
                        "## Twelve-factor config\n\nStore configuration in environment variables, not in code. An "
                        ".env file is convenient locally but must never be committed.\n\n## Secrets\n\nPasswords "
                        "and API keys belong in a secret manager or orchestrator secrets, injected at runtime. "
                        "Rotate secrets regularly and grant the least privilege needed.",
                    ),
                ],
            ),
            (
                "Kubernetes essentials",
                "Deploy, expose and scale workloads on a cluster.",
                [
                    (
                        "Pods, Deployments and Services",
                        "## Core objects\n\nA Pod is the smallest deployable unit and wraps one or more containers. "
                        "A Deployment manages a ReplicaSet to keep the desired number of Pods running and performs "
                        "rolling updates. A Service gives Pods a stable virtual IP and DNS name and load-balances "
                        "traffic across them.\n\n## Declarative management\n\nYou describe desired state in YAML "
                        "manifests and apply them with kubectl apply; controllers continuously reconcile reality "
                        "towards that state.",
                    ),
                    (
                        "Probes, config and autoscaling",
                        "## Health probes\n\nA liveness probe restarts a container that is stuck; a readiness probe "
                        "removes a Pod from Service endpoints until it can serve traffic.\n\n## ConfigMaps and "
                        "Secrets\n\nConfigMaps hold non-sensitive configuration and Secrets hold sensitive values; "
                        "both can be injected as environment variables.\n\n## Autoscaling\n\nA "
                        "HorizontalPodAutoscaler adds or removes replicas based on metrics such as CPU utilisation.",
                    ),
                    (
                        "Ingress and rollouts",
                        "## Ingress\n\nAn Ingress routes external HTTP traffic to Services by host and path and "
                        "usually terminates TLS.\n\n## Safe rollouts\n\nRolling updates replace Pods gradually. "
                        "Combine them with readiness probes and kubectl rollout undo to recover quickly from a "
                        "bad release.",
                    ),
                ],
            ),
        ],
        "assignments": [
            (
                "Containerise a web application",
                "Write a production-quality multi-stage Dockerfile for the sample app and a compose file "
                "with a database. Explain each decision.",
                "Multi-stage build with small runtime image\nNon-root user and health check\n"
                "Compose file with healthy startup order\nClear explanation",
                2,
            ),
            (
                "Deploy to Kubernetes",
                "Write Deployment, Service and Ingress manifests for your app with liveness and readiness "
                "probes, then describe your rollout strategy.",
                "Correct manifests\nMeaningful probes\nRollout and rollback strategy",
                16,
            ),
        ],
        "quiz": (
            "Containers and orchestration",
            [
                (
                    "What is the main benefit of a multi-stage Docker build?",
                    [
                        "Faster networking",
                        "A smaller runtime image without build tools",
                        "Automatic scaling",
                        "Encrypted layers",
                    ],
                    1,
                    "Only the built artefacts are copied into the slim final stage.",
                ),
                (
                    "Which Kubernetes object keeps a desired number of Pods running?",
                    ["Service", "Ingress", "Deployment", "ConfigMap"],
                    2,
                    "A Deployment manages ReplicaSets to maintain replica count.",
                ),
                (
                    "What does a readiness probe control?",
                    [
                        "Whether the Pod receives Service traffic",
                        "Container restarts",
                        "Image pulls",
                        "Node scheduling",
                    ],
                    0,
                    "Unready Pods are removed from Service endpoints.",
                ),
                (
                    "How do containers on the same Docker network find each other?",
                    [
                        "By MAC address",
                        "By service name via built-in DNS",
                        "Only by IP",
                        "They cannot",
                    ],
                    1,
                    "Docker's embedded DNS resolves service names.",
                ),
            ],
        ),
    },
    {
        "title": "Machine Learning Foundations",
        "owner": "maya.chen@coursecore.dev",
        "category": "AI & Machine Learning",
        "level": "intermediate",
        "status": "published",
        "cover_color": "#db2777",
        "tags": ["machine-learning", "python", "scikit-learn"],
        "summary": "Understand how models learn, how to evaluate them and how to avoid common traps.",
        "description": (
            "Build intuition for supervised learning, train your first models with scikit-learn and "
            "learn to evaluate them honestly with the right metrics and validation strategy."
        ),
        "modules": [
            (
                "What is machine learning?",
                "Core ideas and vocabulary.",
                [
                    (
                        "Learning from data",
                        "## Definition\n\nMachine learning builds models that learn patterns from data instead of "
                        "following hand-written rules. In supervised learning each training example has features "
                        "and a known label; the model learns a mapping from features to labels.\n\n## Types of "
                        "problems\n\nClassification predicts a category, such as spam or not spam. Regression "
                        "predicts a number, such as a house price. Unsupervised learning, like clustering, finds "
                        "structure without labels.",
                    ),
                    (
                        "Training, validation and test sets",
                        "## Splitting data\n\nTrain the model on the training set, tune choices on a validation set "
                        "and report final performance once on a held-out test set. Never let test data influence "
                        "training decisions.\n\n## Cross-validation\n\nk-fold cross-validation rotates the "
                        "validation fold across the data, giving a more reliable estimate when data is limited.",
                    ),
                ],
            ),
            (
                "Supervised learning",
                "Train and compare classic models.",
                [
                    (
                        "Linear and logistic regression",
                        "## Linear regression\n\nLinear regression fits a straight line (or hyperplane) that "
                        "minimises squared error between predictions and targets.\n\n## Logistic regression\n\n"
                        "Despite its name, logistic regression is a classification model. It passes a linear "
                        "combination of features through the sigmoid function to output a probability between 0 "
                        "and 1.",
                    ),
                    (
                        "Decision trees and ensembles",
                        "## Decision trees\n\nA decision tree splits data with a sequence of feature thresholds. "
                        "Trees are easy to interpret but overfit when grown too deep.\n\n## Ensembles\n\nA random "
                        "forest averages many trees trained on bootstrap samples, reducing variance. Gradient "
                        "boosting builds trees sequentially, each correcting the errors of the previous ones.",
                    ),
                    (
                        "Overfitting and regularisation",
                        "## Bias and variance\n\nOverfitting happens when a model memorises noise in the training "
                        "data and performs poorly on new data. Underfitting happens when the model is too simple "
                        "to capture the pattern.\n\n## Regularisation\n\nRegularisation penalises model complexity. "
                        "L2 regularisation (ridge) shrinks weights; L1 (lasso) can drive some weights to zero. "
                        "More data and early stopping also reduce overfitting.",
                    ),
                ],
            ),
            (
                "Evaluating models",
                "Measure what matters.",
                [
                    (
                        "Classification metrics",
                        "## Beyond accuracy\n\nAccuracy misleads on imbalanced data. Precision is the share of "
                        "predicted positives that are truly positive; recall is the share of actual positives the "
                        "model finds. The F1 score is the harmonic mean of precision and recall.\n\n## The "
                        "confusion matrix\n\nA confusion matrix tabulates true positives, false positives, true "
                        "negatives and false negatives, making error types visible.",
                    ),
                    (
                        "Regression metrics and baselines",
                        "## Error metrics\n\nMean absolute error (MAE) averages absolute errors and is easy to "
                        "explain. Root mean squared error (RMSE) penalises large errors more heavily.\n\n## "
                        "Baselines\n\nAlways compare against a simple baseline, such as predicting the mean. A "
                        "complex model that cannot beat the baseline is not useful.",
                    ),
                ],
            ),
        ],
        "assignments": [
            (
                "Train and evaluate a classifier",
                "Train two classifiers on the provided dataset, compare them with cross-validation and "
                "report precision, recall and F1. Discuss which model you would deploy and why.",
                "Correct data splitting\nAppropriate metrics\nComparison against a baseline\n"
                "Reasoned recommendation",
                6,
            ),
        ],
        "quiz": (
            "ML fundamentals",
            [
                (
                    "Logistic regression is used for…",
                    [
                        "Regression of continuous values",
                        "Classification",
                        "Clustering",
                        "Dimensionality reduction",
                    ],
                    1,
                    "It outputs a probability for a class.",
                ),
                (
                    "Which metric is the harmonic mean of precision and recall?",
                    ["Accuracy", "RMSE", "F1 score", "AUC"],
                    2,
                    "F1 balances precision and recall.",
                ),
                (
                    "Overfitting means the model…",
                    [
                        "Is too simple",
                        "Memorises noise and generalises poorly",
                        "Trains too slowly",
                        "Uses too little data",
                    ],
                    1,
                    "An overfit model fits training noise.",
                ),
            ],
        ),
    },
    {
        "title": "UX Research Methods",
        "owner": "sofia.rossi@coursecore.dev",
        "category": "Design",
        "level": "beginner",
        "status": "draft",
        "cover_color": "#ea580c",
        "tags": ["ux", "research", "design"],
        "summary": "Plan and run user research that changes product decisions.",
        "description": "Interviews, usability testing and synthesis — the essentials of product research.",
        "modules": [
            (
                "Planning research",
                "Ask the right questions.",
                [
                    (
                        "Research questions",
                        "## Start with decisions\n\nGood research starts from a product decision you need to make. "
                        "Turn it into research questions, then choose a method that can answer them.",
                    ),
                    (
                        "Recruiting participants",
                        "## Who to talk to\n\nRecruit participants who match the behaviours you care about. Five "
                        "participants per segment often reveal most usability problems.",
                    ),
                ],
            ),
        ],
        "assignments": [],
        "quiz": None,
    },
]

SAMPLE_SUBMISSION = (
    "I started by loading the data and checking df.info() to understand the column types and "
    "missing values. I converted the date column with pd.to_datetime and filled missing sales "
    "values with the median of each region, because the distribution was skewed and the median "
    "is robust to outliers. I removed 14 duplicate rows. Using groupby on region I computed total "
    "and average sales. The North region leads total sales, but the West has the highest average "
    "order value, which suggests fewer but larger customers. I would recommend investigating the "
    "West region's customer mix. My notebook runs top to bottom and every cleaning step is "
    "documented in Markdown cells."
)

ANNOUNCEMENTS = [
    (
        "Welcome to the course!",
        "Introduce yourself in the first lesson and set a weekly study goal.",
    ),
    (
        "Office hours this Thursday",
        "Bring your questions — we'll walk through the first assignment together.",
    ),
]

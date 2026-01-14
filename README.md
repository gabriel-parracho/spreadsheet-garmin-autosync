# 🏃 Garmin Workout Sync CLI

A robust, interactive CLI tool to synchronize running workouts from a local CSV file to Garmin Connect.

## ✨ Features

- **Dry-Run by Default**: Parse and preview all workouts before any API calls
- **Interactive Confirmation**: Requires explicit user approval before upload
- **Overwrite Logic**: Automatically replaces existing workouts with the same name
- **Error Resilience**: Continues processing even if individual uploads fail
- **Rich Console Output**: Beautiful formatted tables with workout summaries

## 🚀 Quick Start

### 1. Installation

```bash
# Clone and enter the project
cd garminscript

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

Create a `.env` file with your Garmin Connect credentials:

```bash
cp .env.example .env
# Edit .env with your credentials
```

```env
GARMIN_EMAIL=your_email@example.com
GARMIN_PASS=your_password
```

> ⚠️ **Security Note**: Keep your `.env` file private and never commit it to version control.

### 3. Create Your Workouts

Edit `workouts.csv` with your training plan:

```csv
date,name,structure
2024-12-16,Easy Run,30' Z2
2024-12-18,Intervals,10' Aq + 6x 400m Z5 / 1' Rec + 5' Des
```

### 4. Run the Tool

```bash
python main.py
```

Or specify a custom CSV file:

```bash
python main.py --file my_training_plan.csv
```

## 📋 CSV Format

### Required Columns

| Column | Description | Format |
|--------|-------------|--------|
| `date` | Workout date | **YYYY-MM-DD** (ISO 8601, strict!) |
| `name` | Workout name | Any text (used for identification) |
| `structure` | Workout DSL | See DSL Cheat Sheet below |

### Important Notes

- **Date format is strict**: Only `YYYY-MM-DD` is accepted (e.g., `2024-12-25`)
- Invalid formats like `25/12/2024` or `12-25-2024` will be rejected
- Column names are case-insensitive

## 📚 DSL Cheat Sheet (Workout Structure Syntax)

### Basic Syntax

| Pattern | Example | Description |
|---------|---------|-------------|
| Duration | `10'` or `10min` | 10 minutes |
| Distance | `5km` or `400m` | Distance in km or meters |
| HR Zone | `Z1` to `Z5` | Heart rate zone target |
| Pace | `@ 5:00` | Pace target (min:sec per km) |
| Separator | `+` | Separates workout blocks |

### Block Types

| Keyword | Example | Step Type |
|---------|---------|-----------|
| `aq`, `warmup` | `10' Aq` | Warmup |
| `des`, `cool` | `5' Des` | Cooldown |
| `rec`, `rest`, `trote` | `1' Rec` | Recovery |
| (default) | `5km Z3` | Interval/Run |

### Repeats

Format: `Nx work / rest`

| Pattern | Description |
|---------|-------------|
| `6x 400m Z5 / 1' Rec` | 6 repeats of 400m at Z5, 1min recovery |
| `4x 1km Z4 / 2' Rec` | 4 repeats of 1km at Z4, 2min recovery |
| `10x 200m / 200m Rec` | 10 repeats of 200m work, 200m jog recovery |

### Complete Examples

```csv
# Easy recovery run
30' Z2

# Classic interval session
10' Aq + 6x 400m Z5 / 1' Rec + 5' Des

# Tempo run
10' Aq + 5km Z3 + 5' Des

# Long run with warmup
15' Aq + 90' Z2 + 5' Des

# Threshold intervals
10' Aq + 4x 1km Z4 / 2' Rec + 5' Des

# Race pace workout
15' Aq + 8km @ 4:30 + 10' Des

# Fartlek session
10' Aq + 8x 2' Z4 / 2' Rec + 10' Des
```

## 🧪 Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=term-missing
```

### Test Coverage

The test suite covers:
- ✅ Date format validation (ISO 8601)
- ✅ Pace to speed conversion (min/km → m/s)
- ✅ Duration parsing (minutes, seconds)
- ✅ Distance parsing (km, meters)
- ✅ Target parsing (HR zones, pace)
- ✅ Step type detection (warmup, cooldown, recovery)
- ✅ Repeat block parsing
- ✅ Complex nested structures

## 🔄 How It Works

```
┌─────────────────┐
│  workouts.csv   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Parse DSL     │──────────────┐
│   (parser.py)   │              │
└────────┬────────┘              │
         │                       │ Validation
         ▼                       │ Errors
┌─────────────────┐              │
│  Display Table  │◄─────────────┘
│   (Dry Run)     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  User Confirms  │──── N ───► Exit
│     [y/N]       │
└────────┬────────┘
         │ Y
         ▼
┌─────────────────┐
│  Login to       │
│  Garmin Connect │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────┐
│  For each workout:                  │
│  1. Check if exists → Delete old    │
│  2. Create new workout              │
│  3. Schedule for date               │
└─────────────────────────────────────┘
```

## ⚠️ Error Handling

- **Invalid dates**: Caught during parsing, workout skipped
- **Parse errors**: Displayed in separate error table
- **API failures**: Logged but don't stop other uploads
- **Missing credentials**: Clear error message before any API calls

## 📁 Project Structure

```
garminscript/
├── main.py           # CLI entry point & orchestration
├── parser.py         # Workout DSL parser
├── garmin_client.py  # Garmin Connect API wrapper
├── config.py         # Environment configuration
├── workouts.csv      # Your workout data
├── requirements.txt  # Python dependencies
├── .env              # Your credentials (not in git!)
├── .env.example      # Credential template
├── README.md         # This file
└── tests/
    ├── __init__.py
    └── test_parser.py  # Parser unit tests
```

## 🔧 Troubleshooting

### "Missing required environment variables"
- Ensure `.env` file exists in project root
- Check that `GARMIN_EMAIL` and `GARMIN_PASS` are set

### "Invalid date format"
- Use strict ISO 8601: `YYYY-MM-DD`
- Example: `2024-12-25` (not `25/12/2024`)

### Authentication Errors
- Verify your Garmin Connect credentials
- Check if your account requires 2FA (may need workaround)

### Workout Not Appearing in Garmin
- Check the schedule date is correct
- Verify the workout was created in Garmin Connect web/app

## 📝 License

MIT License - Feel free to use and modify!

---

Made with ❤️ for runners who love automation

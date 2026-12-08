//! ForgeTask: a small, dependency-free task management command-line application.
//!
//! The program demonstrates a conventional Rust application structure:
//! domain types, validation, persistence, command parsing, and presentation.
//! Data is stored in a tab-separated file in the current working directory.
//!
//! Usage:
//!   forgetask add "Prepare database migration"
//!   forgetask list
//!   forgetask complete 1
//!   forgetask remove 1
//!   forgetask stats
//!   forgetask help
//!
//! This example intentionally uses only the Rust standard library.

use std::env;
use std::error::Error;
use std::fmt;
use std::fs::{self, File, OpenOptions};
use std::io::{self, BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

const DATA_FILE: &str = "forgetask.db";
const MAX_TITLE_LENGTH: usize = 180;
const MAX_TASKS: usize = 100_000;
const FILE_VERSION: &str = "FORGETASK_V1";

type AppResult<T> = Result<T, AppError>;

#[derive(Debug)]
enum AppError {
    Io(io::Error),
    InvalidInput(String),
    CorruptData { line: usize, reason: String },
    NotFound(u64),
    CapacityReached,
}

impl fmt::Display for AppError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Io(error) => write!(formatter, "I/O error: {error}"),
            Self::InvalidInput(message) => write!(formatter, "invalid input: {message}"),
            Self::CorruptData { line, reason } => {
                write!(formatter, "corrupt data on line {line}: {reason}")
            }
            Self::NotFound(id) => write!(formatter, "task {id} was not found"),
            Self::CapacityReached => write!(formatter, "task capacity has been reached"),
        }
    }
}

impl Error for AppError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Io(error) => Some(error),
            _ => None,
        }
    }
}

impl From<io::Error> for AppError {
    fn from(error: io::Error) -> Self {
        Self::Io(error)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum TaskStatus {
    Pending,
    Completed,
}

impl TaskStatus {
    fn as_str(self) -> &'static str {
        match self {
            Self::Pending => "pending",
            Self::Completed => "completed",
        }
    }

    fn parse(value: &str) -> Option<Self> {
        match value {
            "pending" => Some(Self::Pending),
            "completed" => Some(Self::Completed),
            _ => None,
        }
    }
}

#[derive(Debug, Clone)]
struct Task {
    id: u64,
    title: String,
    status: TaskStatus,
    created_at: u64,
    completed_at: Option<u64>,
}

impl Task {
    fn new(id: u64, title: String, created_at: u64) -> Self {
        Self {
            id,
            title,
            status: TaskStatus::Pending,
            created_at,
            completed_at: None,
        }
    }

    fn complete(&mut self, timestamp: u64) {
        self.status = TaskStatus::Completed;
        self.completed_at = Some(timestamp);
    }

    fn is_pending(&self) -> bool {
        self.status == TaskStatus::Pending
    }
}

#[derive(Debug, Default)]
struct TaskStore {
    tasks: Vec<Task>,
    next_id: u64,
}

impl TaskStore {
    fn new() -> Self {
        Self {
            tasks: Vec::new(),
            next_id: 1,
        }
    }

    fn load(path: &Path) -> AppResult<Self> {
        if !path.exists() {
            return Ok(Self::new());
        }

        let file = File::open(path)?;
        let reader = BufReader::new(file);
        let mut lines = reader.lines();
        let header = lines.next().transpose()?.unwrap_or_default();

        if header != FILE_VERSION {
            return Err(AppError::CorruptData {
                line: 1,
                reason: "unsupported file header".to_string(),
            });
        }

        let mut store = Self::new();

        for (index, line_result) in lines.enumerate() {
            let line_number = index + 2;
            let line = line_result?;
            if line.trim().is_empty() {
                continue;
            }

            let task = decode_task(&line, line_number)?;
            store.next_id = store.next_id.max(task.id.saturating_add(1));
            store.tasks.push(task);

            if store.tasks.len() > MAX_TASKS {
                return Err(AppError::CapacityReached);
            }
        }

        store.ensure_unique_ids()?;
        Ok(store)
    }

    fn save(&self, path: &Path) -> AppResult<()> {
        let temporary_path = temporary_path_for(path);
        let result = self.write_to(&temporary_path);

        if let Err(error) = result {
            let _ = fs::remove_file(&temporary_path);
            return Err(error);
        }

        if path.exists() {
            fs::remove_file(path)?;
        }
        fs::rename(temporary_path, path)?;
        Ok(())
    }

    fn write_to(&self, path: &Path) -> AppResult<()> {
        let mut file = OpenOptions::new()
            .create(true)
            .truncate(true)
            .write(true)
            .open(path)?;

        writeln!(file, "{FILE_VERSION}")?;

        for task in &self.tasks {
            writeln!(file, "{}", encode_task(task))?;
        }

        file.sync_all()?;
        Ok(())
    }

    fn add(&mut self, title: &str) -> AppResult<&Task> {
        let title = validate_title(title)?;

        if self.tasks.len() >= MAX_TASKS {
            return Err(AppError::CapacityReached);
        }

        let id = self.next_id;
        self.next_id = self.next_id.saturating_add(1);
        self.tasks.push(Task::new(id, title, unix_timestamp()?));

        self.tasks
            .last()
            .ok_or_else(|| AppError::InvalidInput("task insertion failed".to_string()))
    }

    fn complete(&mut self, id: u64) -> AppResult<&Task> {
        let task = self.find_mut(id)?;
        if task.is_pending() {
            task.complete(unix_timestamp()?);
        }
        Ok(task)
    }

    fn remove(&mut self, id: u64) -> AppResult<Task> {
        let position = self
            .tasks
            .iter()
            .position(|task| task.id == id)
            .ok_or(AppError::NotFound(id))?;

        Ok(self.tasks.remove(position))
    }

    fn find(&self, id: u64) -> AppResult<&Task> {
        self.tasks
            .iter()
            .find(|task| task.id == id)
            .ok_or(AppError::NotFound(id))
    }

    fn find_mut(&mut self, id: u64) -> AppResult<&mut Task> {
        self.tasks
            .iter_mut()
            .find(|task| task.id == id)
            .ok_or(AppError::NotFound(id))
    }

    fn pending(&self) -> impl Iterator<Item = &Task> {
        self.tasks.iter().filter(|task| task.is_pending())
    }

    fn completed(&self) -> impl Iterator<Item = &Task> {
        self.tasks.iter().filter(|task| !task.is_pending())
    }

    fn ensure_unique_ids(&self) -> AppResult<()> {
        let mut ids = self.tasks.iter().map(|task| task.id).collect::<Vec<_>>();
        ids.sort_unstable();

        if ids.windows(2).any(|pair| pair[0] == pair[1]) {
            return Err(AppError::InvalidInput(
                "duplicate task identifiers found".to_string(),
            ));
        }

        Ok(())
    }
}

#[derive(Debug)]
enum Command {
    Add(String),
    List,
    Complete(u64),
    Remove(u64),
    Stats,
    Help,
}

impl Command {
    fn parse(arguments: &[String]) -> AppResult<Self> {
        let Some(action) = arguments.first() else {
            return Ok(Self::Help);
        };

        match action.as_str() {
            "add" => {
                let title = arguments[1..].join(" ");
                if title.trim().is_empty() {
                    return Err(AppError::InvalidInput(
                        "provide a title after 'add'".to_string(),
                    ));
                }
                Ok(Self::Add(title))
            }
            "list" => Ok(Self::List),
            "complete" => Ok(Self::Complete(parse_id(arguments, "complete")?)),
            "remove" => Ok(Self::Remove(parse_id(arguments, "remove")?)),
            "stats" => Ok(Self::Stats),
            "help" | "--help" | "-h" => Ok(Self::Help),
            unknown => Err(AppError::InvalidInput(format!(
                "unknown command '{unknown}'"
            ))),
        }
    }
}

fn parse_id(arguments: &[String], command: &str) -> AppResult<u64> {
    let raw = arguments.get(1).ok_or_else(|| {
        AppError::InvalidInput(format!("'{command}' requires a task identifier"))
    })?;

    raw.parse::<u64>().map_err(|_| {
        AppError::InvalidInput(format!("'{raw}' is not a valid positive identifier"))
    })
}

fn validate_title(title: &str) -> AppResult<String> {
    let normalized = title.split_whitespace().collect::<Vec<_>>().join(" ");

    if normalized.is_empty() {
        return Err(AppError::InvalidInput(
            "task title cannot be empty".to_string(),
        ));
    }

    if normalized.chars().count() > MAX_TITLE_LENGTH {
        return Err(AppError::InvalidInput(format!(
            "task title cannot exceed {MAX_TITLE_LENGTH} characters"
        )));
    }

    if normalized.chars().any(char::is_control) {
        return Err(AppError::InvalidInput(
            "task title contains unsupported control characters".to_string(),
        ));
    }

    Ok(normalized)
}

fn encode_task(task: &Task) -> String {
    let title = escape_field(&task.title);
    let completed_at = task
        .completed_at
        .map(|value| value.to_string())
        .unwrap_or_else(|| "-".to_string());

    format!(
        "{}\t{}\t{}\t{}\t{}",
        task.id,
        task.status.as_str(),
        task.created_at,
        completed_at,
        title
    )
}

fn decode_task(line: &str, line_number: usize) -> AppResult<Task> {
    let fields = line.splitn(5, '\t').collect::<Vec<_>>();

    if fields.len() != 5 {
        return Err(AppError::CorruptData {
            line: line_number,
            reason: "expected five tab-separated fields".to_string(),
        });
    }

    let id = fields[0].parse::<u64>().map_err(|_| AppError::CorruptData {
        line: line_number,
        reason: "invalid identifier".to_string(),
    })?;

    let status = TaskStatus::parse(fields[1]).ok_or_else(|| AppError::CorruptData {
        line: line_number,
        reason: "unknown task status".to_string(),
    })?;

    let created_at = fields[2].parse::<u64>().map_err(|_| AppError::CorruptData {
        line: line_number,
        reason: "invalid creation timestamp".to_string(),
    })?;

    let completed_at = if fields[3] == "-" {
        None
    } else {
        Some(fields[3].parse::<u64>().map_err(|_| AppError::CorruptData {
            line: line_number,
            reason: "invalid completion timestamp".to_string(),
        })?)
    };

    let title = unescape_field(fields[4]).ok_or_else(|| AppError::CorruptData {
        line: line_number,
        reason: "invalid escaped title".to_string(),
    })?;

    if id == 0 || title.is_empty() {
        return Err(AppError::CorruptData {
            line: line_number,
            reason: "identifier and title must be non-empty".to_string(),
        });
    }

    if (status == TaskStatus::Completed) != completed_at.is_some() {
        return Err(AppError::CorruptData {
            line: line_number,
            reason: "status and completion timestamp do not match".to_string(),
        });
    }

    Ok(Task {
        id,
        title,
        status,
        created_at,
        completed_at,
    })
}

fn escape_field(value: &str) -> String {
    value
        .replace('\\', "\\\\")
        .replace('\t', "\\t")
        .replace('\n', "\\n")
        .replace('\r', "\\r")
}

fn unescape_field(value: &str) -> Option<String> {
    let mut output = String::with_capacity(value.len());
    let mut characters = value.chars();

    while let Some(character) = characters.next() {
        if character != '\\' {
            output.push(character);
            continue;
        }

        match characters.next()? {
            '\\' => output.push('\\'),
            't' => output.push('\t'),
            'n' => output.push('\n'),
            'r' => output.push('\r'),
            _ => return None,
        }
    }

    Some(output)
}

fn unix_timestamp() -> AppResult<u64> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .map_err(|error| AppError::InvalidInput(format!("system clock error: {error}")))
}

fn temporary_path_for(path: &Path) -> PathBuf {
    let mut temporary = path.as_os_str().to_os_string();
    temporary.push(".tmp");
    PathBuf::from(temporary)
}

fn print_task(task: &Task) {
    let marker = match task.status {
        TaskStatus::Pending => "[ ]",
        TaskStatus::Completed => "[x]",
    };

    println!("{:>5}  {}  {}", task.id, marker, task.title);
}

fn print_list(store: &TaskStore) {
    if store.tasks.is_empty() {
        println!("No tasks have been created.");
        return;
    }

    println!(" ID     STATE  TITLE");
    println!(" ----   -----  ----------------------------------------");

    for task in &store.tasks {
        print_task(task);
    }
}

fn print_stats(store: &TaskStore) {
    let total = store.tasks.len();
    let pending = store.pending().count();
    let completed = store.completed().count();

    println!("Task statistics");
    println!("---------------");
    println!("Total:      {total}");
    println!("Pending:    {pending}");
    println!("Completed:  {completed}");

    if total > 0 {
        let percentage = (completed as f64 / total as f64) * 100.0;
        println!("Completion: {percentage:.1}%");
    }
}

fn print_help() {
    println!("ForgeTask - local task management");
    println!();
    println!("USAGE:");
    println!("  forgetask <COMMAND>");
    println!();
    println!("COMMANDS:");
    println!("  add <title>     Create a task");
    println!("  list            Display all tasks");
    println!("  complete <id>   Mark a task as completed");
    println!("  remove <id>     Delete a task");
    println!("  stats           Display task statistics");
    println!("  help            Display this help message");
    println!();
    println!("DATA:");
    println!("  Tasks are stored in ./forgetask.db");
}

fn execute(command: Command, store: &mut TaskStore) -> AppResult<bool> {
    match command {
        Command::Add(title) => {
            let task = store.add(&title)?;
            println!("Created task {}: {}", task.id, task.title);
            Ok(true)
        }
        Command::List => {
            print_list(store);
            Ok(false)
        }
        Command::Complete(id) => {
            let task = store.complete(id)?;
            println!("Completed task {}: {}", task.id, task.title);
            Ok(true)
        }
        Command::Remove(id) => {
            let task = store.remove(id)?;
            println!("Removed task {}: {}", task.id, task.title);
            Ok(true)
        }
        Command::Stats => {
            print_stats(store);
            Ok(false)
        }
        Command::Help => {
            print_help();
            Ok(false)
        }
    }
}

fn run() -> AppResult<()> {
    let arguments = env::args().skip(1).collect::<Vec<_>>();
    let command = Command::parse(&arguments)?;
    let data_path = Path::new(DATA_FILE);
    let mut store = TaskStore::load(data_path)?;

    let changed = execute(command, &mut store)?;
    if changed {
        store.save(data_path)?;
    }

    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("error: {error}");
        std::process::exit(1);
    }
}
//!
//! Engineering notes
//! ================
//!
//! Domain model
//! -----------
//! Task is the central domain entity. It owns its identifier, title, status,
//! creation timestamp, and optional completion timestamp. The type keeps
//! related state together so callers do not need parallel collections.
//!
//! TaskStatus is deliberately an enum rather than a free-form string.
//! This makes invalid status values harder to represent inside the program.
//! Conversion to and from text is isolated at the persistence boundary.
//!
//! Store responsibilities
//! ----------------------
//! TaskStore owns the collection and the next identifier. Mutations happen
//! through methods instead of exposing the vector to command handlers.

//! Time and threads as the Floor uses them. In the program they are std's own and nothing else. A check without a terminal (board/ground.rs) has others
//! in their place: there time stands still, and only a pause that nobody works through goes by, at once.
#[cfg(not(test))]
pub use std::{
    thread::{sleep, spawn},
    time::{Instant, SystemTime},
};
#[cfg(test)]
pub use still::*;

#[cfg(test)]
mod still {
    use std::cell::Cell;
    use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering::SeqCst};
    use std::sync::{Condvar, LazyLock, Mutex};
    use std::time::Duration;

    /// So many microseconds were jumped over.
    static JUMPED: AtomicU64 = AtomicU64::new(0);
    /// The helpers that are at work and not asleep.
    static BUSY: AtomicUsize = AtomicUsize::new(0);
    static FELL: AtomicBool = AtomicBool::new(false);
    /// Until when the others sleep: nobody jumps past that. And whether the board counts that one as on its way to a file meanwhile.
    static ASLEEP: Mutex<Vec<(Instant, bool)>> = Mutex::new(Vec::new());
    thread_local!(static COUNTED: Cell<bool> = const { Cell::new(false) });
    thread_local!(static HOLDS: Cell<bool> = const { Cell::new(false) });

    #[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
    pub struct Instant(std::time::Instant);

    impl Instant {
        pub fn now() -> Instant {
            static BEGAN: LazyLock<std::time::Instant> = LazyLock::new(std::time::Instant::now);
            Instant(*BEGAN + Duration::from_micros(JUMPED.load(SeqCst)))
        }
        pub fn elapsed(&self) -> Duration {
            Instant::now().saturating_duration_since(*self)
        }
        pub fn duration_since(&self, t: Instant) -> Duration {
            self.saturating_duration_since(t)
        }
        pub fn saturating_duration_since(&self, t: Instant) -> Duration {
            self.0.saturating_duration_since(t.0)
        }
    }

    impl std::ops::Add<Duration> for Instant {
        type Output = Instant;
        fn add(self, d: Duration) -> Instant {
            Instant(self.0 + d)
        }
    }

    /// The time of day is the real one, and what was jumped over.
    pub struct SystemTime;

    impl SystemTime {
        pub fn now() -> std::time::SystemTime {
            std::time::SystemTime::now() + Duration::from_micros(JUMPED.load(SeqCst))
        }
    }

    /// How often something was done that somebody may wait for.
    static NEWS: (Mutex<u64>, Condvar) = (Mutex::new(0), Condvar::new());
    thread_local!(static HEARD: Cell<u64> = const { Cell::new(0) });

    /// Whoever waits looks again. A pause of 1 ms would do too, but macOS makes many of it for a program that goes behind others.
    pub fn news() {
        *NEWS.0.lock().unwrap() += 1;
        NEWS.1.notify_all();
    }
    /// Until there is news that this thread has not heard of, and a moment at the most.
    pub fn wait() {
        let mut n = NEWS.0.lock().unwrap();
        if *n == HEARD.get() {
            n = NEWS.1.wait_timeout(n, Duration::from_millis(1)).unwrap().0;
        }
        HEARD.set(*n);
    }

    /// A helper that waits for its next task has something to do from here on, and is done with it.
    pub fn begin() {
        BUSY.fetch_add(1, SeqCst);
    }
    pub fn end() {
        BUSY.fetch_sub(1, SeqCst);
        news();
    }

    /// Says that a helper is done, also when it panics: else the time would stand still for a minute, and the check would name the clock.
    struct AtWork;

    impl Drop for AtWork {
        fn drop(&mut self) {
            if std::thread::panicking() {
                FELL.store(true, SeqCst);
            }
            end();
        }
    }

    /// Whether a helper has panicked since the last time that somebody asked. Nobody joins it, so a check would stay green.
    pub fn fell() -> bool {
        FELL.swap(false, SeqCst)
    }

    /// A helper with one task. While it is at work the time stands still.
    pub fn spawn(f: impl FnOnce() + Send + 'static) -> std::thread::JoinHandle<()> {
        begin();
        std::thread::spawn(move || {
            COUNTED.set(true);
            let _at_work = AtWork;
            f();
        })
    }

    pub fn sleep(d: Duration) {
        let (until, counted) = (Instant::now() + d, COUNTED.get());
        let one = (until, HOLDS.get());
        ASLEEP.lock().unwrap().push(one);
        if counted {
            end();
        }
        while Instant::now() < until {
            wait();
        }
        if counted {
            begin();
        }
        let mut all = ASLEEP.lock().unwrap();
        if let Some(i) = all.iter().position(|t| *t == one) {
            all.remove(i);
        }
    }

    pub fn busy() -> bool {
        BUSY.load(SeqCst) > 0
    }
    /// This helper keeps `pending` of the board up until it is done, also while it sleeps.
    pub fn holds() {
        HOLDS.set(true);
    }
    /// How many of those sleep.
    pub fn asleep() -> usize {
        ASLEEP.lock().unwrap().iter().filter(|t| t.1).count()
    }
    /// Whether any helper is at work or asleep.
    pub fn waits() -> bool {
        busy() || !ASLEEP.lock().unwrap().is_empty()
    }

    /// The board waits so long for a key, and nobody sleeps through it. `works` is that something else is at work.
    pub fn over(ms: i32, works: bool) {
        let next = ASLEEP.lock().unwrap().iter().min().map(|t| t.0.saturating_duration_since(Instant::now()));
        // A movement in steps of a few milliseconds is for eyes, so here it has fewer pictures.
        let far = Duration::from_millis(ms.max(40) as u64).min(next.unwrap_or(Duration::MAX));
        if works || busy() || far.is_zero() {
            return wait();
        }
        JUMPED.fetch_add(far.as_micros() as u64 + 1, SeqCst);
        if next.is_some() {
            news();
        }
    }

    #[test]
    fn a_helper_that_panics_is_done_and_somebody_hears_of_it() {
        let was = BUSY.load(SeqCst);
        assert!(spawn(|| panic!("this one is part of the check")).join().is_err());
        assert!(BUSY.load(SeqCst) == was && fell() && !fell());
    }
}

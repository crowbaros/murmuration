use super::*;
use crate::weather::WeatherState;

type Request = (Shot, Option<WeatherSample>, Option<[f64; 2]>);

fn shot(cue: Option<&str>, moment: f64, elapsed: f64) -> Shot {
    Shot {
        width: 1920,
        height: 1080,
        moment,
        time: moment + elapsed,
        cue: cue.map(String::from),
        seed: 9801,
        locked: false,
        natural: false,
        exclude: vec![],
        reduced: false,
        dim: false,
        wall: None,
        portrait_area: None,
        limit: 8192,
    }
}

/// Every cue, then ordinary flight in different light, weather and places.
fn requests(script: &Script) -> Vec<Request> {
    let schedule = script.schedule().unwrap();
    let mut requests: Vec<Request> = schedule
        .cues
        .values()
        .map(|cue| {
            let moment = schedule.cue_moment(cue).unwrap();
            (shot(Some(cue), moment, 9.6), None, None)
        })
        .collect();
    let rain = WeatherState::climate(9801, 0).sample();
    for moment in [0., 691., 7632., 166171.602, 166716.322, 383626.] {
        let plain = shot(None, moment, 0.);
        let gentle = Shot {
            reduced: true,
            locked: true,
            ..plain.clone()
        };
        requests.push((plain.clone(), Some(rain), None));
        requests.push((plain, None, Some([-33.9, 18.4])));
        requests.push((gentle, None, None));
    }
    requests
}

/// The replies of every entry point, as text.
fn replies(script: &Script, (shot, weather, observer): &Request) -> [String; 4] {
    let arrival: String = script.context.with(|js| {
        let compose: Function = js.eval(include_str!("../../script/arrival.js")).unwrap();
        let request = serde_json::to_string(shot).unwrap();
        compose.call((request,)).catch(&js).unwrap()
    });
    let wind = script.wind(shot.time, *weather).unwrap();
    [
        script.sample_text(shot, *weather, *observer).unwrap(),
        format!("{:?} {:?}", wind.velocity, wind.front),
        arrival,
        format!(
            "{:?}",
            script
                .moments(shot.moment, shot.locked, &[], *observer, 200., 30)
                .unwrap()
        ),
    ]
}

#[test]
fn results_depend_only_on_the_arguments() {
    let script = Script::new(&vec![0; 246348]).unwrap();
    let requests = requests(&script);
    let first: Vec<_> = requests.iter().map(|r| replies(&script, r)).collect();
    let shared = script.clone();
    // Nothing the script remembers between calls may show in a reply.
    let fresh = Script::new(&vec![0; 246348]).unwrap();
    for (request, expected) in requests.iter().zip(&first).rev() {
        for script in [&shared, &fresh] {
            assert_eq!(&replies(script, request), expected, "{request:?}");
        }
    }
}

#[test]
fn the_choreography_never_reads_a_clock_or_a_random_source() {
    // Replace them before loading, in case a module keeps its own reference.
    // A Date made from a given value is still allowed.
    let context = Script::engine().unwrap();
    context.with(|js| {
        js.eval::<(), _>(
            "{
              const refuse = (name) => () => { throw Error(name + ' is not allowed') }
              Math.random = refuse('Math.random')
              Date.now = refuse('Date.now')
              const clock = refuse('the current date')
              globalThis.Date = new Proxy(Date, {
                apply: clock,
                construct: (date, values) => values.length ? new date(...values) : clock(),
              })
              Date.prototype.constructor = Date
              Object.defineProperty(globalThis, 'performance', { get: refuse('performance') })
            }",
        )
        .catch(&js)
        .unwrap();
        for source in [
            "Math.random()",
            "Date.now()",
            "Date()",
            "new Date()",
            "new Date(0).constructor.now()",
            "performance.now()",
        ] {
            let result = js.eval::<(), _>(source).catch(&js);
            let error = result.unwrap_err().to_string();
            assert!(error.contains("is not allowed"), "{source}: {error}");
        }
        let year: i32 = js.eval("new Date(0).getUTCFullYear()").unwrap();
        assert_eq!(year, 1970);
    });
    let script = Script::load(context, &vec![0; 246348]).unwrap();
    for request in requests(&script) {
        replies(&script, &request);
    }
}

#[test]
fn an_exception_is_an_error_and_the_next_call_still_works() {
    let script = Script::new(&vec![0; 246348]).unwrap();
    let good = shot(Some("great"), 691., 9.6);
    let expected = script.sample_text(&good, None, None).unwrap();
    let error = script
        .sample(&shot(Some("unwritten"), 691., 9.6), None, None)
        .err()
        .unwrap()
        .to_string();
    assert!(error.starts_with("sampling flight: "), "{error}");
    assert!(error.contains("Unknown event"), "{error}");
    assert_eq!(script.sample_text(&good, None, None).unwrap(), expected);
}

/* Minimal ES3/ES5-safe JSON polyfill for ExtendScript hosts (Photoshop CC 2015 - 2025+). */
if (typeof JSON !== "object") {
    JSON = {};
}

(function () {
    "use strict";

    var rxEscapable = /[\\"\u0000-\u001f\u007f-\u009f\u00ad\u0600-\u0604\u070f\u17b4\u17b5\u200c-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufff0-\uffff]/g;
    var rxOne = /^[\],:{}\s]*$/;
    var rxTwo = /\\(?:["\\\/bfnrt]|u[0-9a-fA-F]{4})/g;
    var rxThree = /"[^"\\\n\r]*"|true|false|null|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?/g;
    var rxFour = /(?:^|:|,)(?:\s*\[)+/g;

    var meta = {
        "\b": "\\b",
        "\t": "\\t",
        "\n": "\\n",
        "\f": "\\f",
        "\r": "\\r",
        "\"": "\\\"",
        "\\": "\\\\"
    };

    function quote(str) {
        rxEscapable.lastIndex = 0;
        return rxEscapable.test(str)
            ? "\"" + str.replace(rxEscapable, function (a) {
                var c = meta[a];
                return typeof c === "string"
                    ? c
                    : "\\u" + ("0000" + a.charCodeAt(0).toString(16)).slice(-4);
            }) + "\""
            : "\"" + str + "\"";
    }

    function stringifyValue(value) {
        if (value === null || value === undefined) {
            return "null";
        }
        var t = typeof value;
        if (t === "boolean") {
            return value ? "true" : "false";
        }
        if (t === "number") {
            return isFinite(value) ? String(value) : "null";
        }
        if (t === "string") {
            return quote(value);
        }
        if (t === "object") {
            if (Object.prototype.toString.call(value) === "[object Array]") {
                var arrParts = [];
                var i;
                for (i = 0; i < value.length; i++) {
                    var elemStr = stringifyValue(value[i]);
                    arrParts.push(elemStr === undefined ? "null" : elemStr);
                }
                return "[" + arrParts.join(",") + "]";
            }
            var objParts = [];
            var k;
            for (k in value) {
                if (Object.prototype.hasOwnProperty.call(value, k)) {
                    var propVal = value[k];
                    if (propVal !== undefined && typeof propVal !== "function") {
                        objParts.push(quote(String(k)) + ":" + stringifyValue(propVal));
                    }
                }
            }
            return "{" + objParts.join(",") + "}";
        }
        return undefined;
    }

    if (typeof JSON.stringify !== "function") {
        JSON.stringify = function (value) {
            return stringifyValue(value);
        };
    }

    if (typeof JSON.parse !== "function") {
        JSON.parse = function (text) {
            var s = String(text);
            if (
                rxOne.test(
                    s
                        .replace(rxTwo, "@")
                        .replace(rxThree, "]")
                        .replace(rxFour, "")
                )
            ) {
                return eval("(" + s + ")");
            }
            throw new SyntaxError("JSON.parse: invalid JSON string");
        };
    }
}());

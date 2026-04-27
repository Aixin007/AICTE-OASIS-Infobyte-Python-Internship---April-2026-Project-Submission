"""
CRYPTEX - Advanced Password Generator & Security Analyzer
Python core backend with Flask API
"""

import random
import string
import secrets
import math
import re
import time
import hashlib
import json
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__, static_folder='.')
CORS(app)

# ─── CHARACTER SETS ────────────────────────────────────────────────────────────
CHARSETS = {
    'lowercase': string.ascii_lowercase,
    'uppercase': string.ascii_uppercase,
    'digits': string.digits,
    'symbols': '!@#$%^&*()_+-=[]{}|;:,.<>?',
    'extended_symbols': '!@#$%^&*()_+-=[]{}|;:,.<>?~`\'"\\/',
    'ambiguous': 'il1Lo0O',
}

COMMON_PASSWORDS = set([
    'password', '123456', 'password123', 'qwerty', 'abc123',
    'monkey', 'letmein', 'dragon', 'master', 'sunshine',
    'princess', 'welcome', 'shadow', 'superman', 'michael',
    '123456789', 'football', 'iloveyou', 'admin', 'login',
    'passw0rd', 'starwars', 'hello', 'charlie', 'donald',
    'password1', '1234567', 'qwerty123', 'sunshine1', 'whatever',
])

# ─── PASSWORD GENERATION ───────────────────────────────────────────────────────
def generate_password(length=16, use_upper=True, use_lower=True, use_digits=True,
                      use_symbols=True, use_extended=False, exclude_ambiguous=False,
                      min_upper=1, min_lower=1, min_digits=1, min_symbols=1,
                      exclude_chars='', custom_words=None):
    """Cryptographically secure password generation with full constraints."""
    
    charset = ''
    required = []
    
    if use_lower:
        lc = CHARSETS['lowercase']
        if exclude_ambiguous:
            lc = ''.join(c for c in lc if c not in CHARSETS['ambiguous'])
        charset += lc
        for _ in range(min_lower):
            required.append(secrets.choice(lc))
    
    if use_upper:
        uc = CHARSETS['uppercase']
        if exclude_ambiguous:
            uc = ''.join(c for c in uc if c not in CHARSETS['ambiguous'])
        charset += uc
        for _ in range(min_upper):
            required.append(secrets.choice(uc))
    
    if use_digits:
        dc = CHARSETS['digits']
        if exclude_ambiguous:
            dc = ''.join(c for c in dc if c not in CHARSETS['ambiguous'])
        charset += dc
        for _ in range(min_digits):
            required.append(secrets.choice(dc))
    
    if use_symbols:
        sc = CHARSETS['extended_symbols'] if use_extended else CHARSETS['symbols']
        charset += sc
        for _ in range(min_symbols):
            required.append(secrets.choice(sc))
    
    # Exclude specific characters
    if exclude_chars:
        charset = ''.join(c for c in charset if c not in exclude_chars)
    
    if not charset:
        charset = string.ascii_letters + string.digits
    
    # Fill remaining length
    remaining = length - len(required)
    password_chars = required + [secrets.choice(charset) for _ in range(max(0, remaining))]
    
    # Shuffle using secrets-grade randomness
    random.shuffle(password_chars)
    password = ''.join(password_chars)
    
    return password


def generate_passphrase(word_count=4, separator='-', capitalize=True):
    """Generate a memorable passphrase using random words."""
    # Extended word list
    words = [
        'correct', 'horse', 'battery', 'staple', 'purple', 'monkey',
        'dragon', 'castle', 'fire', 'storm', 'cloud', 'thunder',
        'silver', 'golden', 'crystal', 'shadow', 'falcon', 'viper',
        'nexus', 'cipher', 'phantom', 'vertex', 'zenith', 'apex',
        'matrix', 'vector', 'quasar', 'pulsar', 'nebula', 'cosmic',
        'arctic', 'glacial', 'radiant', 'stellar', 'lunar', 'solar',
        'atomic', 'quantum', 'digital', 'binary', 'neural', 'cyber',
        'neon', 'laser', 'plasma', 'fusion', 'turbo', 'hyper'
    ]
    selected = [secrets.choice(words) for _ in range(word_count)]
    if capitalize:
        selected = [w.capitalize() for w in selected]
    # Add a number for extra security
    selected.append(str(secrets.randbelow(9999)).zfill(4))
    return separator.join(selected)


# ─── STRENGTH ANALYSIS ────────────────────────────────────────────────────────
def analyze_password(password):
    """Comprehensive password strength analysis."""
    
    result = {
        'password': password,
        'length': len(password),
        'entropy': 0,
        'score': 0,           # 0-100
        'level': '',          # WEAK / FAIR / STRONG / FORTRESS
        'crack_time': '',
        'crack_time_seconds': 0,
        'charset_size': 0,
        'issues': [],
        'strengths': [],
        'char_distribution': {},
        'pattern_analysis': {},
        'suggestions': [],
    }
    
    if not password:
        result['level'] = 'NONE'
        return result
    
    # Charset detection
    charset_size = 0
    has_lower = bool(re.search(r'[a-z]', password))
    has_upper = bool(re.search(r'[A-Z]', password))
    has_digit = bool(re.search(r'\d', password))
    has_symbol = bool(re.search(r'[^a-zA-Z0-9]', password))
    
    if has_lower: charset_size += 26
    if has_upper: charset_size += 26
    if has_digit: charset_size += 10
    if has_symbol: charset_size += 32
    
    result['charset_size'] = charset_size
    
    # Entropy calculation
    if charset_size > 0:
        entropy = len(password) * math.log2(charset_size)
        result['entropy'] = round(entropy, 2)
    
    # Pattern analysis
    patterns = {}
    patterns['sequential_letters'] = bool(re.search(r'(abc|bcd|cde|def|efg|fgh|ghi|hij|ijk|jkl|klm|lmn|mno|nop|opq|pqr|qrs|rst|stu|tuv|uvw|vwx|wxy|xyz)', password.lower()))
    patterns['sequential_digits'] = bool(re.search(r'(012|123|234|345|456|567|678|789|890)', password))
    patterns['repeated_chars'] = bool(re.search(r'(.)\1{2,}', password))
    patterns['keyboard_walk'] = bool(re.search(r'(qwer|wert|erty|rtyu|tyui|yuio|uiop|asdf|sdfg|dfgh|fghj|ghjk|hjkl|zxcv|xcvb|cvbn|vbnm)', password.lower()))
    patterns['is_common'] = password.lower() in COMMON_PASSWORDS
    patterns['all_same_case'] = password.isalpha() and (password.islower() or password.isupper())
    patterns['only_letters'] = password.isalpha()
    patterns['only_digits'] = password.isdigit()
    result['pattern_analysis'] = patterns
    
    # Score calculation (0-100)
    score = 0
    
    # Length scoring (up to 40 pts)
    length = len(password)
    if length >= 20: score += 40
    elif length >= 16: score += 35
    elif length >= 12: score += 25
    elif length >= 8: score += 15
    elif length >= 6: score += 8
    else: score += 2
    
    # Charset diversity (up to 30 pts)
    if has_lower: score += 5
    if has_upper: score += 7
    if has_digit: score += 8
    if has_symbol: score += 10
    
    # Entropy bonus (up to 20 pts)
    entropy = result['entropy']
    if entropy >= 100: score += 20
    elif entropy >= 80: score += 15
    elif entropy >= 60: score += 10
    elif entropy >= 40: score += 5
    
    # Pattern penalties
    if patterns['is_common']: score -= 40
    if patterns['sequential_letters']: score -= 10
    if patterns['sequential_digits']: score -= 10
    if patterns['repeated_chars']: score -= 8
    if patterns['keyboard_walk']: score -= 12
    if patterns['all_same_case']: score -= 5
    if patterns['only_letters']: score -= 8
    if patterns['only_digits']: score -= 10
    if length < 8: score -= 20
    
    score = max(0, min(100, score))
    result['score'] = score
    
    # Level assignment
    if score >= 80: result['level'] = 'FORTRESS'
    elif score >= 60: result['level'] = 'STRONG'
    elif score >= 35: result['level'] = 'FAIR'
    else: result['level'] = 'WEAK'
    
    # Crack time estimation (offline attack: 1 billion hashes/sec)
    combinations = charset_size ** length if charset_size > 0 else 1
    crack_seconds = combinations / 2 / 1_000_000_000  # avg case, 1B/s
    result['crack_time_seconds'] = crack_seconds
    result['crack_time'] = format_crack_time(crack_seconds)
    
    # Issues
    issues = []
    if length < 8: issues.append('Password is too short (< 8 chars)')
    if not has_upper: issues.append('No uppercase letters')
    if not has_lower: issues.append('No lowercase letters')
    if not has_digit: issues.append('No numbers')
    if not has_symbol: issues.append('No special symbols')
    if patterns['is_common']: issues.append('This is a commonly used password')
    if patterns['sequential_digits']: issues.append('Contains sequential numbers')
    if patterns['sequential_letters']: issues.append('Contains sequential letters')
    if patterns['keyboard_walk']: issues.append('Contains keyboard walk pattern')
    if patterns['repeated_chars']: issues.append('Contains repeated characters')
    result['issues'] = issues
    
    # Strengths
    strengths = []
    if length >= 16: strengths.append(f'Good length ({length} characters)')
    if has_upper and has_lower: strengths.append('Mixed case letters')
    if has_digit: strengths.append('Contains numbers')
    if has_symbol: strengths.append('Contains special symbols')
    if entropy >= 60: strengths.append(f'High entropy ({entropy:.1f} bits)')
    if not any(patterns.values()): strengths.append('No common patterns detected')
    result['strengths'] = strengths
    
    # Char distribution
    dist = {}
    for char in password:
        if char in string.ascii_lowercase: dist['lowercase'] = dist.get('lowercase', 0) + 1
        elif char in string.ascii_uppercase: dist['uppercase'] = dist.get('uppercase', 0) + 1
        elif char in string.digits: dist['digits'] = dist.get('digits', 0) + 1
        else: dist['symbols'] = dist.get('symbols', 0) + 1
    result['char_distribution'] = dist
    
    # Suggestions
    if not has_upper: result['suggestions'].append('Add uppercase letters')
    if not has_lower: result['suggestions'].append('Add lowercase letters')
    if not has_digit: result['suggestions'].append('Add numbers')
    if not has_symbol: result['suggestions'].append('Add special characters like !@#$%')
    if length < 16: result['suggestions'].append('Increase length to at least 16 characters')
    if patterns['keyboard_walk']: result['suggestions'].append('Avoid keyboard patterns like "qwerty"')
    
    return result


def format_crack_time(seconds):
    if seconds < 1: return 'Instantly'
    if seconds < 60: return f'{int(seconds)} seconds'
    if seconds < 3600: return f'{int(seconds/60)} minutes'
    if seconds < 86400: return f'{int(seconds/3600)} hours'
    if seconds < 2592000: return f'{int(seconds/86400)} days'
    if seconds < 31536000: return f'{int(seconds/2592000)} months'
    if seconds < 3153600000: return f'{int(seconds/31536000)} years'
    if seconds < 3.154e13: return f'{int(seconds/3153600000)} thousand years'
    if seconds < 3.154e16: return f'{int(seconds/3.154e13)} million years'
    return 'Heat death of the universe'


# ─── GAN SIMULATION ───────────────────────────────────────────────────────────
def gan_simulate(rounds=5, target_score=75):
    """
    Simulate a GAN-like adversarial password generation process.
    Generator tries to create strong passwords.
    Discriminator evaluates and pushes back.
    """
    history = []
    
    # Start with a weak seed
    current_length = 6
    use_upper = False
    use_symbols = False
    generation = 0
    
    for i in range(rounds):
        generation += 1
        
        # Generator step: evolve strategy
        if i > 0 and history:
            last = history[-1]
            if last['discriminator_verdict'] == 'REJECTED':
                # Evolve: increase complexity
                current_length = min(current_length + 2, 20)
                if not use_upper: use_upper = True
                elif not use_symbols: use_symbols = True
        
        password = generate_password(
            length=current_length,
            use_upper=use_upper,
            use_lower=True,
            use_digits=True,
            use_symbols=use_symbols,
            min_upper=1 if use_upper else 0,
            min_symbols=1 if use_symbols else 0,
        )
        
        analysis = analyze_password(password)
        score = analysis['score']
        
        # Discriminator verdict
        verdict = 'ACCEPTED' if score >= target_score else 'REJECTED'
        confidence = round(score / 100, 3)
        
        history.append({
            'round': generation,
            'password': password,
            'score': score,
            'entropy': analysis['entropy'],
            'level': analysis['level'],
            'crack_time': analysis['crack_time'],
            'discriminator_verdict': verdict,
            'discriminator_confidence': confidence,
            'generator_strategy': {
                'length': current_length,
                'use_upper': use_upper,
                'use_symbols': use_symbols,
            },
            'discriminator_reason': analysis['issues'][:2] if analysis['issues'] else ['Meets security threshold'],
        })
        
        if verdict == 'ACCEPTED':
            break
    
    return {
        'rounds': len(history),
        'converged': history[-1]['discriminator_verdict'] == 'ACCEPTED',
        'final_password': history[-1]['password'],
        'final_score': history[-1]['score'],
        'history': history,
    }


# ─── HASH GENERATION ──────────────────────────────────────────────────────────
def generate_hashes(password):
    """Generate various hash representations of the password."""
    encoded = password.encode('utf-8')
    return {
        'md5': hashlib.md5(encoded).hexdigest(),
        'sha1': hashlib.sha1(encoded).hexdigest(),
        'sha256': hashlib.sha256(encoded).hexdigest(),
        'sha512': hashlib.sha512(encoded).hexdigest(),
    }


# ─── BATCH GENERATION ─────────────────────────────────────────────────────────
def batch_generate(count=10, **kwargs):
    """Generate multiple passwords at once."""
    passwords = []
    for _ in range(count):
        pwd = generate_password(**kwargs)
        analysis = analyze_password(pwd)
        passwords.append({
            'password': pwd,
            'score': analysis['score'],
            'level': analysis['level'],
            'entropy': analysis['entropy'],
            'crack_time': analysis['crack_time'],
        })
    return sorted(passwords, key=lambda x: x['score'], reverse=True)


# ─── API ROUTES ────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory('.', 'index.html')


@app.route('/api/generate', methods=['POST'])
def api_generate():
    data = request.json or {}
    try:
        password = generate_password(
            length=data.get('length', 16),
            use_upper=data.get('use_upper', True),
            use_lower=data.get('use_lower', True),
            use_digits=data.get('use_digits', True),
            use_symbols=data.get('use_symbols', True),
            use_extended=data.get('use_extended', False),
            exclude_ambiguous=data.get('exclude_ambiguous', False),
            min_upper=data.get('min_upper', 1),
            min_lower=data.get('min_lower', 1),
            min_digits=data.get('min_digits', 1),
            min_symbols=data.get('min_symbols', 1),
            exclude_chars=data.get('exclude_chars', ''),
        )
        analysis = analyze_password(password)
        hashes = generate_hashes(password)
        return jsonify({'success': True, 'password': password, 'analysis': analysis, 'hashes': hashes})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/analyze', methods=['POST'])
def api_analyze():
    data = request.json or {}
    password = data.get('password', '')
    analysis = analyze_password(password)
    hashes = generate_hashes(password) if password else {}
    return jsonify({'success': True, 'analysis': analysis, 'hashes': hashes})


@app.route('/api/passphrase', methods=['POST'])
def api_passphrase():
    data = request.json or {}
    phrase = generate_passphrase(
        word_count=data.get('word_count', 4),
        separator=data.get('separator', '-'),
        capitalize=data.get('capitalize', True),
    )
    analysis = analyze_password(phrase)
    return jsonify({'success': True, 'passphrase': phrase, 'analysis': analysis})


@app.route('/api/gan', methods=['POST'])
def api_gan():
    data = request.json or {}
    result = gan_simulate(
        rounds=data.get('rounds', 8),
        target_score=data.get('target_score', 75),
    )
    return jsonify({'success': True, 'result': result})


@app.route('/api/batch', methods=['POST'])
def api_batch():
    data = request.json or {}
    passwords = batch_generate(
        count=min(data.get('count', 10), 50),
        length=data.get('length', 16),
        use_upper=data.get('use_upper', True),
        use_lower=data.get('use_lower', True),
        use_digits=data.get('use_digits', True),
        use_symbols=data.get('use_symbols', True),
    )
    return jsonify({'success': True, 'passwords': passwords})


@app.route('/api/hashes', methods=['POST'])
def api_hashes():
    data = request.json or {}
    password = data.get('password', '')
    if not password:
        return jsonify({'success': False, 'error': 'No password provided'}), 400
    return jsonify({'success': True, 'hashes': generate_hashes(password)})


if __name__ == '__main__':
    import sys
    import os
    # Fix Windows console encoding
    if sys.platform == 'win32':
        os.system('chcp 65001 >nul 2>&1')
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    print("")
    print("  *** CRYPTEX v1.0 - CORE ENGINE ***")
    print("  Running on: http://localhost:5000")
    print("  Open index.html in browser OR visit http://localhost:5000")
    print("  Press CTRL+C to stop")
    print("")
    app.run(debug=False, port=5000, host='0.0.0.0')


# python app.py
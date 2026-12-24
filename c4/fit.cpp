// C++17 finite-pool, label-isolated ask/tell engine.
#include "ard.hpp"
#include <array>
#include <iostream>
#include <iomanip>
#include <ctime>
#include <string>
#include <random>
#include <utility>
using namespace std;
using Vec = vector<double>;
using Matrix = vector<Vec>;
static double avg(const Vec &v) { return accumulate(v.begin(), v.end(), 0.) / v.size(); }
struct Input {
    int N, d, h;
    Matrix X, Z;
    vector<int> cat, ext;
    Vec prior;
    void read() {
        if (!(cin >> N >> d >> h) || N < 1 || d < 1 || h < 0)
            throw runtime_error("bad schema");
        cat.resize(d);
        for (int &c : cat)
            cin >> c;
        ext = cat;
        ext.resize(d + h);
        Z.assign(N, Vec(d + h));
        X.resize(N);
        prior.resize(N);
        for (int i = 0; i < N; i++) {
            for (double &a : Z[i])
                cin >> a;
            cin >> prior[i];
            X[i] = Vec(Z[i].begin(), Z[i].begin() + d);
        }
        if (!cin)
            throw runtime_error("bad features");
    }
};
// Grow a small response-dependent language on *only* the paid observations.
// Fit orthogonal residuals greedily. Duplicate / collinear directions drop out.
struct Term {
    int a, b, type;
    double value(const Vec &x) const {
        double u = x[a], v = x[b];
        if (type == 0)
            return u;
        if (type == 1)
            return u * v;
        if (type == 2)
            return (u + .08) / (u + v + .16);
        if (type == 3)
            return log(.1 + u);
        return (1. - u) * (1. - v);
    }
};
static Matrix discover(const Matrix &x, const vector<int> &cat, const vector<int> &seen,
                       const Vec &y, string &description) {
    int d = int(x[0].size()), n = int(y.size());
    vector<Term> pool;
    for (int j = 0; j < d; j++)
        if (!cat[j]) {
            pool.push_back({j, j, 0});
            pool.push_back({j, j, 3});
            if (d <= 40)
                for (int k = j; k < d; k++)
                    if (!cat[k]) {
                        pool.push_back({j, k, 1});
                        if (k > j) {
                            pool.push_back({j, k, 2});
                            pool.push_back({j, k, 4});
                        }
                    }
        }
    Vec r = y;
    double m = avg(y);
    for (double &v : r)
        v -= m;
    Matrix basis, features(x.size());
    vector<int> cols;
    for (int step = 0; step < min(4, 1 + n / 9); step++) {
        int choice = -1;
        double strength = 0, coeff = 0;
        Vec direction;
        for (int j = 0; j < int(pool.size()); j++) {
            if (find(cols.begin(), cols.end(), j) != cols.end())
                continue;
            Vec v(n);
            for (int i = 0; i < n; i++)
                v[i] = pool[j].value(x[seen[i]]);
            double a = avg(v);
            for (double &b : v)
                b -= a;
            double orig = ard::detail::dot(v, v);
            for (auto &u : basis) {
                double beta = ard::detail::dot(u, v);
                for (int i = 0; i < n; i++)
                    v[i] -= beta * u[i];
            }
            double energy = ard::detail::dot(v, v);
            if (energy < max(1.e-12, .08 * orig))
                continue;
            double z = ard::detail::dot(v, r) / sqrt(energy);
            double merit = abs(z) * (pool[j].type == 0 ? 1. : .90);
            if (merit > strength) {
                choice = j;
                strength = merit;
                coeff = z;
                direction = v;
                for (double &q : direction)
                    q /= sqrt(energy);
            }
        }
        if (choice < 0)
            break;
        cols.push_back(choice);
        basis.push_back(direction);
        for (int i = 0; i < n; i++)
            r[i] -= coeff * direction[i];
        Term t = pool[choice];
        description +=
            (step ? "," : "") + to_string(t.type) + "." + to_string(t.a) + "." + to_string(t.b);
        double lo = 1.e300, hi = -lo;
        for (auto &row : x) {
            double v = t.value(row);
            lo = min(lo, v);
            hi = max(hi, v);
        }
        for (size_t i = 0; i < x.size(); i++)
            features[i].push_back((t.value(x[i]) - lo) / max(hi - lo, 1.e-12));
    }
    if (description.empty())
        description = "-";
    return features;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    cout << setprecision(17);
    Input a;
    a.read();
    int n;
    auto vector_out = [](const Vec &v) {
        for (double x : v)
            cout << x << " ";
        cout << "\n";
    };
    while (cin >> n) {
        vector<int> paid(n);
        Vec y(n);
        for (int j = 0; j < n; j++)
            cin >> paid[j] >> y[j];
        string terms;
        discover(a.X, a.cat, paid, y, terms);
        double mean = 0;
        for (int i = 0; i < n; ++i)
            mean += (y[i] - mean) / (i + 1.);
        for (double &v : y)
            v -= mean;
        double scale = sqrt(ard::detail::dot(y, y) / n);
        if (!(scale > 0))
            scale = 1.;
        for (double &v : y)
            v /= scale;
        auto f = ard::detail::Trainer(a.X, a.cat, paid, y).fit();
        cout << terms << " " << mean << " " << scale << " "
             << .01 * exp(2. * f.params.back()) + 1.e-9 << "\n";
        vector_out(f.weights);
        vector_out(f.alpha);
        cout << flush;
    }
}

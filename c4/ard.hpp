#pragma once

// Finite-pool Matérn-5/2 GP with per-coordinate length scales and EI.
// All parameters are fitted afresh using only (seen, y). No state crosses calls.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <utility>
#include <vector>

namespace ard {
namespace detail {
using Vec = std::vector<double>;
using Mat = std::vector<Vec>;

inline double dot(const Vec &a, const Vec &b) {
    return std::inner_product(a.begin(), a.end(), b.begin(), 0.);
}

inline double sqdist(double a, double b, int categorical) {
    return categorical ? double(a != b) : (a - b) * (a - b);
}

inline double kernel(double r) {
    // A Gaussian intercept with variance equal to the signal variance.
    return 1. + (1. + r * (1. + r / 3.)) * std::exp(-r);
}

struct Fit {
    Vec params, grad, weights, chol, alpha;
    double cost = std::numeric_limits<double>::infinity();
    double variance = 1.;
};

class Trainer {
    const Vec &y;
    int n, d;
    Vec distances, base;

  public:
    Trainer(const Mat &X, const std::vector<int> &cat, const std::vector<int> &seen,
            const Vec &response)
        : y(response), n(int(seen.size())), d(int(cat.size())), distances(n * (n - 1) / 2 * d),
          base(d) {
        // The shared shift lets the MAP fit change overall smoothness
        // without paying a separate prior penalty for every dimension.
        for (int k = 0; k < d; ++k) {
            const double scale = cat[k] ? 1. : .5;
            base[k] = 5. / (scale * scale * d);
        }
        int t = 0;
        for (int i = 1; i < n; ++i)
            for (int j = 0; j < i; ++j)
                for (int k = 0; k < d; ++k)
                    distances[t++] = sqdist(X[seen[i]][k], X[seen[j]][k], cat[k]);
    }

    Fit evaluate(const Vec &z) const {
        Fit f;
        for (double a : z)
            if (!(std::abs(a) < 8.))
                return f;
        f.params = z;
        f.grad = z;
        f.weights.resize(d);
        for (int k = 0; k < d; ++k)
            f.weights[k] = base[k] * std::exp(-2. * (.8 * z[0] + .9 * z[k + 1]));
        const double noise = .01 * std::exp(2. * z.back());
        // Fit covariance s^2 [K + (noise + jitter) I].
        Vec dk(n * (n - 1) / 2);
        Vec &L = f.chol;
        L.assign(n * n, 0.);
        int t = 0;
        double logdet_half = 0.;
        for (int i = 0; i < n; ++i) {
            auto li = L.data() + i * n;
            double diag = 2. + noise + 1.e-9;
            for (int j = 0; j < i; ++j, ++t) {
                const auto delta = distances.data() + t * d;
                double r = 0.;
                for (int k = 0; k < d; ++k)
                    r += delta[k] * f.weights[k];
                r = std::sqrt(r);
                const double e = std::exp(-r);
                dk[t] = (1. + r) * e / 3.;
                double a = 1. + (1. + r * (1. + r / 3.)) * e;
                const auto lj = L.data() + j * n;
                for (int k = 0; k < j; ++k)
                    a -= li[k] * lj[k];
                li[j] = a / lj[j];
                diag -= li[j] * li[j];
            }
            if (!(diag > 0.))
                return f;
            li[i] = std::sqrt(diag);
            logdet_half += std::log(li[i]);
        }
        // Gaussian likelihood, unit-normal z priors, inverse-gamma(1,2)
        // prior on signal variance. Profile out its conditional mode.
        Vec &alpha = f.alpha;
        alpha = y;
        for (int i = 0; i < n; ++i) {
            for (int j = 0; j < i; ++j)
                alpha[i] -= L[i * n + j] * alpha[j];
            alpha[i] /= L[i * n + i];
        }
        f.variance = (dot(alpha, alpha) + 4.) / (n + 4.);
        f.cost = logdet_half + .5 * ((n + 4.) * std::log(f.variance) + dot(z, z));
        for (int i = n - 1; i >= 0; --i) {
            for (int j = i + 1; j < n; ++j)
                alpha[i] -= L[j * n + i] * alpha[j];
            alpha[i] /= L[i * n + i];
        }
        // Store inverse(L)^T row-major. Gradient is half the contraction
        // of [K^-1 - alpha alpha^T / s^2] with each covariance derivative.
        Vec inv(n * n, 0.);
        for (int i = 0; i < n; ++i) {
            auto row = inv.data() + i * n;
            row[i] = 1. / L[i * n + i];
            for (int j = i + 1; j < n; ++j) {
                double a = 0.;
                for (int k = i; k < j; ++k)
                    a -= L[j * n + k] * row[k];
                row[j] = a / L[j * n + j];
            }
        }
        Vec gradient(d, 0.);
        t = 0;
        for (int i = 0; i < n; ++i) {
            const auto ri = inv.data() + i * n;
            for (int j = 0; j <= i; ++j) {
                const auto rj = inv.data() + j * n;
                double h = -alpha[i] * alpha[j] / f.variance;
                for (int k = i; k < n; ++k)
                    h += ri[k] * rj[k];
                if (i == j) {
                    f.grad.back() += noise * h;
                } else {
                    const auto delta = distances.data() + t * d;
                    const double b = h * dk[t++];
                    for (int k = 0; k < d; ++k)
                        gradient[k] += b * delta[k];
                }
            }
        }
        for (int k = 0; k < d; ++k) {
            const double h = gradient[k] * f.weights[k];
            f.grad[0] += .8 * h;
            f.grad[k + 1] += .9 * h;
        }
        return f;
    }

    Fit fit() const {
        const int m = d + 2;
        Vec start(m, 0.);
        Fit cur = evaluate(start);
        for (double a : {-1.25, 1.25}) {
            start[0] = a;
            Fit cand = evaluate(start);
            if (cand.cost < cur.cost)
                cur = std::move(cand);
        }
        if (!std::isfinite(cur.cost))
            throw std::runtime_error("ARD covariance factorization failed");
        // Full BFGS with Armijo line search on dimensionless parameters.
        Vec H(m * m, 0.), step(m), trial(m), dg(m), h(m);
        for (int i = 0; i < m; ++i)
            H[i * m + i] = 1.;
        for (int it = 0; it < 22 && dot(cur.grad, cur.grad) > 1.e-8; ++it) {
            for (int i = 0; i < m; ++i)
                step[i] =
                    -std::inner_product(cur.grad.begin(), cur.grad.end(), H.begin() + i * m, 0.);
            const double slope = dot(step, cur.grad);
            if (!(slope < 0.))
                break;
            double w = std::min(1., 2. / std::sqrt(dot(step, step)));
            Fit next;
            for (int k = 0; k < 14; ++k, w *= .5) {
                for (int i = 0; i < m; ++i)
                    trial[i] = cur.params[i] + w * step[i];
                next = evaluate(trial);
                if (next.cost <= cur.cost + 1.e-4 * w * slope)
                    break;
            }
            if (!(next.cost < cur.cost))
                break;
            for (int i = 0; i < m; ++i) {
                step[i] = next.params[i] - cur.params[i];
                dg[i] = next.grad[i] - cur.grad[i];
            }
            const double p = dot(step, dg);
            if (p > 1.e-12) {
                for (int i = 0; i < m; ++i)
                    h[i] = std::inner_product(dg.begin(), dg.end(), H.begin() + i * m, 0.);
                const double a = (1. + dot(dg, h) / p) / p;
                for (int i = 0; i < m; ++i)
                    for (int j = 0; j < m; ++j)
                        H[i * m + j] +=
                            a * step[i] * step[j] - (step[i] * h[j] + h[i] * step[j]) / p;
            }
            const double gain = cur.cost - next.cost;
            cur = std::move(next);
            if (gain < 1.e-9)
                break;
        }
        return cur;
    }
};
} // namespace detail
} // namespace ard

import numpy as np


def y(x):
    return np.exp(-3 * x) * np.sin(4*x)

A, B = 0.0, 3.7 #Given interval

def antiderivative(x):
    return np.exp(-3*x) * (-3 * np.sin(4*x) - 4 * np.cos(4 * x)) / 25
exact_interval = antiderivative(B) - antiderivative(A)
True_val=4/25

#Composite Trapezoid
def composite_trapezoid(f, a, b, N):
    x = np.linspace(a, b, N+1)
    fx=f(x)
    h = (b-a) / N
    return h * (fx[0] / 2 + np.sum(fx[1:-1]) + fx[-1] / 2)
N_trap = 10
I_trap = composite_trapezoid(y, A, B, N_trap)
for N in (50, 100, 1000):
    print(f"Trapezoid Result (N={N:<4}) = {composite_trapezoid(y, A, B, N):.10f}")

#Composite gauss4
gauss_nodes = np.array([-0.8611363115940526, -0.3399810435848563,
                         0.3399810435848563,  0.8611363115940526])
gauss_weights = np.array([0.3478548451374538, 0.6521451548625461,
                          0.6521451548625461, 0.3478548451374538]) #Nodes & Weights for 4 point rule

def gauss4(f, a, b):
    x = (b-a) / 2 * gauss_nodes + (a+b) / 2 #Map nodes from [-1, 1] to [a, b]
    return (b-a) / 2 * np.sum(gauss_weights * f(x)) #Change of variables adds (b-a)/2 factor

def composite_gauss4(f, a, b, N):
    edges = np.linspace(a, b, N+1)
    total = 0.0
    for i in range(N):
        total += gauss4(f, edges[i], edges[i + 1])
    return total

I_gauss = composite_gauss4(y, A, B, 3)
print(f"Gauss 4-pt Result (N = 3) = {I_gauss:.10f}")

#Adaptive simpson
def simpson(f, a, b):
    m = (a + b)/ 2
    return (b - a) / 6 * (f(a) + 4*f(m) + f(b))

def adaptive_simpson(f, a, b, tol, depth=0, max_depth = 50):
    m = (a + b) / 2
    whole = simpson(f, a, b) #Oone big simpson
    left = simpson(f, a, m) #Two half simpsons
    right = simpson(f, m, b)
    diff = left + right - whole #error

    if depth >= max_depth or abs(diff) <= 15 * tol:
        return left + right + diff / 15 #Accept and add richardson correction for extra efficiency
    return (adaptive_simpson(f, a, m, tol/2, depth + 1, max_depth) + adaptive_simpson(f, m, b, tol / 2, depth + 1, max_depth)) #or recurse on each half with half tolerance
I_adapt = adaptive_simpson(y, A, B, 1e-6)
print(f"Adaptive Simpson Result (tol=1e-6) = {I_adapt:.10f}")

#Compare

print(f"Trapezoid Abs Error N=10: {abs(I_trap - exact_interval):.3e}")
print(f"Gauss 4pt Abs Error N=3: {abs(I_gauss - exact_interval):.3e}")
print(f"Adaptive Abs Error: {abs(I_adapt - exact_interval):.3e}")
print("Errors vs 4/25:")
print(f"Trapezoid N=10: {abs(I_trap - True_val):.3e}")
print(f"Gauss 4pt N=3: {abs(I_gauss - True_val):.3e}")
print(f"Adaptive: {abs(I_adapt - True_val):.3e}")
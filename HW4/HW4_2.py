import numpy as np


#Part 1
def trapezoid(a, b, fa, fb):

    return (b - a) * (fa+fb) / 2 #Trapezoid formula

t = np.array([0, 1, 2, 3, 4, 5, 6, 7], dtype=float) #Importing given data
rate = np.array([2.015, 3.822, 4.002, 3.989, 8.881, 15.033, 48.890, 17.402])
dose = 0.0
for i in range(len(t) - 1): #Computing the trapezoid of the data between any spacing
    dose += trapezoid(t[i], t[i + 1], rate[i], rate[i + 1])
print(f"Total dose for the shift (trapezoid) = {dose:.4f}uSv")

#Part 2
annual = dose*365
limit = 50000
print(f"Dose over 365 days = {annual:.1f} uSv")
print("Exceeds limit?", "YES" if np.any(annual > limit) else "NO")

#Part 3
h = 1.0
second_diff = (rate[2:] - 2 * rate[1:-1] + rate[:-2]) / h**2 #Estimate with second difference of the data
fpp_max = np.max(np.abs(second_diff))
err_est = (t[-1] - t[0]) * h**2 / 12 * fpp_max #Composite trapezoid error equation
print(f"Approx. worst-case truncation error = {err_est:.1f} uSv per shift, = {err_est * 365:.0f} uSv per year")

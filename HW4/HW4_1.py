
def trapezoid(a, b, fa, fb):

    return (b - a) * (fa+fb) / 2 #Trapezoid formula

def f1(x):
    return x + 2

def f2(x):
    return x**3 + 1

a, b = 0.0, 2.0

I1 = trapezoid(a, b, f1(a), f1(b)) #f1(0) = 2, f1(2) = 4
I2 = trapezoid(a, b, f2(a), f2(b)) #f2(0) = 1, f2(2) = 9

print(f"Trapezoid integral of f1 = {I1}, (By hand =6)")
print(f"Trapezoid integral of f2 = {I2}, (By hand =6)")
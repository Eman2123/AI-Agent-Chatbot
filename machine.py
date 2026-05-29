import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression

# Sample dataset
data = {
    'area': [1000, 1500, 2000, 2500, 3000],
    'rooms': [2, 3, 3, 4, 5],
    'price': [20000, 30000, 40000, 50000, 60000]
}

df = pd.DataFrame(data)

# Features aur target
X = df[['area', 'rooms']]
y = df['price']

# Train-test split
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2)

# Model
model = LinearRegression()
model.fit(X_train, y_train)

# Prediction
prediction = model.predict([[2200, 3]])

print("Predicted Price:", prediction[0])
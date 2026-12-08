module path_bd5f42 (
    input clk,
    input rst,
    input en,
    output reg [4:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 5'd18;
    else if (en) q <= {q[3:0], q[4]} ^ ({5{q[4]}} & 5'b00010);
  end
endmodule

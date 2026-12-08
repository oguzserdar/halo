module logic_764e2a (
    input clk,
    input rst,
    input en,
    output reg [5:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 6'd25;
    else if (en) q <= {q[4:0], q[5]} ^ ({6{q[5]}} & 6'b000100);
  end
endmodule

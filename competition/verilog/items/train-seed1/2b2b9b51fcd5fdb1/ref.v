module cell_bb5ec8 (
    input clk,
    input rst,
    input en,
    output reg [5:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 6'd32;
    else if (en) q <= {q[4:0], q[5]} ^ ({6{q[5]}} & 6'b101010);
  end
endmodule

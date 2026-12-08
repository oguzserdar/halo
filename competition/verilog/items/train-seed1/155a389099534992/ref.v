module cell_66288d (
    input [3:0] addr,
    input ena,
    output reg [15:0] lines
);
  always @* begin
    lines = 16'd0;
    if (ena) lines[addr] = 1'b1;
  end
endmodule
